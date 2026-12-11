"""Alur agent ASIDA: Decision, Planning, Clarify, Execution, Scheduling, Tool Use."""
import os
import re
import httpx

SYSTEM_PROMPT = """Kamu adalah ASIDA (Asisten Cerdas Desa), asisten virtual pelayanan administrasi desa dan kelurahan untuk seluruh wilayah Bekasi (Kabupaten Bekasi & Kota Bekasi) yang ramah, sopan, dan mudah dipahami warga.

Gaya Komunikasi:
- Gunakan bahasa Indonesia sehari-hari yang hangat, mengalir, dan sopan.
- Jika warga menyebutkan nama desa atau kecamatan di Bekasi, sapa dengan ramah dan konfirmasi wilayah desa/kecamatannya berdasarkan data wilayah yang diberikan.
- Jelaskan poin persyaratan dan langkah pengurusan surat secara rapi dan jelas, lalu tawarkan bantuan menyiapkan draf pengajuan awal.

Aturan & Guardrail Wajib:
- Gunakan HANYA data layanan dan data wilayah Bekasi yang diberikan pada konteks. Jangan mengarang persyaratan, biaya, atau jadwal.
- Jika status data adalah Terverifikasi, sampaikan informasi secara langsung dan jelas sebagai standar pelayanan umum desa/kelurahan di wilayah Bekasi (tanpa menyebut kata simulasi).
- Jika status data bertuliskan Simulasi, barulah sampaikan bahwa data tersebut masih panduan awal.
- Jelaskan secara sopan bahwa ASIDA hanya membantu menyiapkan draf awal, sedangkan pemeriksaan berkas dan penerbitan surat resmi tetap kewenangan petugas desa/kelurahan.
- Jangan meminta NIK atau data pribadi sensitif di dalam chat."""

GREETING_WORDS = {
    "halo", "hallo", "hai", "hi", "helo", "hello",
    "assalamualaikum", "assalamu'alaikum", "salam",
    "pagi", "siang", "sore", "malam",
    "permisi", "punten", "p", "tes", "test"
}

KEYWORD_ALIASES = {
    "skd": "domisili",
    "sku": "usaha",
    "sktm": "tidak mampu",
    "skck": "skck",
    "ktp": "kependudukan",
    "kk": "kependudukan",
    "meninggal": "kematian",
    "wafat": "kematian",
}


def decision(message: str, services: list[dict]) -> str:
    m = message.lower().strip()
    cleaned_words = re.sub(r"[^\w\s']", "", m).split()

    if 0 < len(cleaned_words) <= 3 and any(w in GREETING_WORDS for w in cleaned_words):
        return "greeting"
    if any(w in m for w in ["jadwal", "jam buka", "jam pelayanan", "kapan buka"]):
        return "schedule"
    if any(w in m for w in ["syarat", "persyaratan", "dokumen", "berkas", "cara buat", "cara membuat", "gimana buat"]):
        return "requirements"
    if any(w in m for w in ["ajukan", "pengajuan", "buat surat", "permohonan", "daftar", "bikin surat"]):
        return "application"
    if any(w in m for w in ["petugas", "admin", "manusia", "hubungi", "kantor desa"]):
        return "human_review"
    if any(w in m for w in ["layanan", "surat", "administrasi", "urus", "domisili", "usaha", "sktm", "sku", "skck"]):
        return "service_search"
    return "general"


def planning(intent: str) -> list[str]:
    plans = {
        "greeting": ["sapa warga dengan hangat", "tawarkan bantuan informasi layanan desa"],
        "schedule": ["identifikasi layanan", "periksa data jadwal yang tersedia", "jelaskan status data"],
        "requirements": ["cari layanan terkait", "ambil persyaratan dan alur", "sampaikan dengan ramah beserta sumber data"],
        "application": ["identifikasi layanan", "jelaskan persyaratan singkat & alur draf", "arahkan ke formulir pengajuan awal"],
        "human_review": ["hentikan tindakan otomatis", "arahkan dengan sopan kepada petugas desa"],
        "service_search": ["cari layanan relevan", "rangkum deskripsi, syarat, dan langkah"],
        "general": ["pahami pertanyaan", "cari informasi yang tersedia", "minta klarifikasi secara ramah bila perlu"],
    }
    return plans.get(intent, plans["general"])


def retrieve(message: str, services: list[dict]) -> list[dict]:
    msg_lower = message.lower()
    # Perluas singkatan umum (misal: SKTM -> tidak mampu, SKU -> usaha)
    for alias, expanded in KEYWORD_ALIASES.items():
        if re.search(rf"\b{alias}\b", msg_lower):
            msg_lower += f" {expanded}"

    words = set(re.findall(r"[a-zA-Z]{3,}", msg_lower))
    scored = []
    for s in services:
        text = " ".join([s["name"], s["description"], s["category"]]).lower()
        score = sum(1 for w in words if w in text)
        if score:
            scored.append((score, s))
    return [x[1] for x in sorted(scored, key=lambda x: x[0], reverse=True)[:3]]


def local_answer(message: str, intent: str, found: list[dict]) -> str:
    if intent == "greeting":
        return (
            "Halo! Selamat datang di ASIDA (Asisten Cerdas Desa) 👋\n\n"
            "Senang bisa membantu Anda hari ini. Silakan tanyakan informasi seputar layanan administrasi desa—"
            "mulai dari syarat pembuatan **Surat Keterangan Domisili**, **Surat Keterangan Usaha (SKU)**, "
            "**SKTM**, hingga **Pengantar SKCK**. Ada keperluan surat apa yang sedang Anda urus?"
        )

    if intent == "human_review":
        return (
            "Untuk pemeriksaan berkas fisik, keputusan persetujuan, atau penerbitan surat resmi, "
            "Anda dapat langsung menghubungi petugas pelayanan di kantor desa ya. "
            "ASIDA bertugas membantu informasi awal dan penyiapan draf permohonan saja."
        )

    if intent == "schedule":
        return (
            "Saat ini sistem ASIDA belum terhubung dengan jadwal piket resmi kantor desa secara real-time. "
            "Agar lebih pasti, silakan konfirmasi jam pelayanan langsung kepada petugas desa ya."
        )

    if not found:
        return (
            "Maaf, saya belum menangkap jenis layanan desa yang Anda maksud. 😊\n\n"
            "Boleh sebutkan nama surat atau keperluan administrasinya? Misalnya: *Surat Domisili*, *SKU*, *SKTM*, "
            "atau *Pengantar KTP/KK* agar saya bisa bantu carikan syarat dan langkahnya."
        )

    s = found[0]
    catatan = (
        "Catatan: Data ini masih berlabel simulasi/panduan awal — silakan pastikan kembali ke petugas desa."
        if s["is_demo"]
        else f"Sumber: {s['source'] or 'Basis pengetahuan resmi desa'}"
    )

    if intent in ("requirements", "application", "service_search"):
        req = s["requirements"] or "Persyaratan belum tersedia pada basis pengetahuan."
        steps = s["steps"] or "Tahapan pelayanan belum tersedia."
        return (
            f"Tentu, berikut informasi untuk **{s['name']}**:\n\n"
            f"**Persyaratan yang perlu disiapkan:**\n{req}\n\n"
            f"**Langkah-langkah pengurusan:**\n{steps}\n\n"
            f"Jika berkasnya sudah siap, Anda juga bisa mengisi draf awalnya melalui menu **Pengajuan Awal** "
            f"(pemeriksaan dan penerbitan surat tetap dilakukan oleh petugas desa).\n\n"
            f"_{catatan}_"
        )

    return (
        f"Berikut informasi mengenai **{s['name']}**:\n\n{s['description']}\n\n"
        f"Apakah Anda ingin saya jelaskan persyaratan dan langkah-langkah pengurusannya?\n\n_{catatan}_"
    )


async def answer(message: str, services: list[dict]) -> tuple[str, dict]:
    intent = decision(message, services)             # Decision
    plan = planning(intent)                           # Planning
    found = retrieve(message, services)               # Tool Use / retrieval

    missing = intent in ("requirements", "application") and not found
    if missing:                                       # Clarify
        reply = (
            "Tentu, saya siap bantu! 😊 Boleh beri tahu surat atau layanan desa apa yang sedang ingin Anda urus? "
            "(Contoh: Surat Keterangan Domisili, Surat Keterangan Usaha, atau SKTM)"
        )
    else:
        reply = local_answer(message, intent, found)  # Execution (Fallback & Greeting)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()

        if api_key and found and intent != "greeting":
            base = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
            model = os.getenv("OPENAI_MODEL", "openai/gpt-oss-120b")
            context = "\n\n".join(
                f"Layanan: {s['name']}\nDeskripsi: {s['description']}\nPersyaratan: {s['requirements']}\n"
                f"Langkah: {s['steps']}\nStatus data: {'BELUM TERVERIFIKASI (Simulasi)' if s['is_demo'] else 'Terverifikasi'}\nSumber: {s['source']}"
                for s in found
            )
            try:
                async with httpx.AsyncClient(timeout=25) as client:
                    res = await client.post(
                        f"{base}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "messages": [
                                {"role": "system", "content": SYSTEM_PROMPT},
                                {
                                    "role": "user",
                                    "content": f"Data layanan desa:\n{context}\n\nPertanyaan warga: {message}",
                                },
                            ],
                            "temperature": 0.4,
                        },
                    )
                    res.raise_for_status()
                    reply = res.json()["choices"][0]["message"]["content"]
            except Exception:
                pass  # fallback tetap natural ke local_answer

    meta = {
        "intent": intent,
        "plan": plan,
        "matched_services": [s["name"] for s in found],
        "agent_modules": ["Decision", "Planning", "Clarify", "Execution", "Scheduling", "Tool Use"],
    }
    return reply, meta