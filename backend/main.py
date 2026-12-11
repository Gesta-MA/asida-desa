import os
import re
import sqlite3
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from backend.agent import answer

# ==========================================
# 1. KONFIGURASI DASAR & DATABASE
# ==========================================
BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env", override=True)
DB = BASE / "asida.db"

app = FastAPI(title="ASIDA API", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE / "frontend"), name="static")

TOKENS: dict[str, datetime] = {}

GREETING_WORDS = {
    "halo", "hallo", "hai", "hi", "helo", "hello",
    "assalamualaikum", "assalamu'alaikum", "salam",
    "pagi", "siang", "sore", "malam",
    "permisi", "punten", "p", "tes", "test"
}


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT,
                requirements TEXT,
                steps TEXT,
                source TEXT,
                is_demo INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                applicant_name TEXT NOT NULL,
                contact TEXT,
                service_id INTEGER,
                details TEXT,
                status TEXT DEFAULT 'Menunggu pemeriksaan petugas',
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                intent TEXT,
                action TEXT,
                actor TEXT,
                created_at TEXT
            );
        """)

        if conn.execute("SELECT COUNT(*) FROM services").fetchone()[0] == 0:
            now = datetime.now().isoformat(timespec="seconds")
            demo_services = [
                (
                    "Surat Keterangan Domisili",
                    "Contoh layanan simulasi untuk membantu warga menemukan informasi domisili.",
                    "Surat keterangan",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
                (
                    "Surat Pengantar",
                    "Contoh layanan simulasi untuk kebutuhan surat pengantar dari desa.",
                    "Surat pengantar",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
                (
                    "Surat Keterangan Usaha",
                    "Contoh layanan simulasi untuk informasi surat keterangan usaha.",
                    "Surat keterangan",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
                (
                    "Surat Keterangan Tidak Mampu",
                    "Contoh layanan simulasi untuk informasi surat keterangan tidak mampu.",
                    "Surat keterangan",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
                (
                    "Administrasi Kependudukan",
                    "Contoh kategori simulasi untuk kebutuhan administrasi kependudukan.",
                    "Administrasi",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
                (
                    "Surat Pengantar Keterangan Lainnya",
                    "Contoh kategori simulasi untuk keperluan surat keterangan lainnya.",
                    "Surat pengantar",
                    "Data simulasi. Persyaratan resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi. Alur resmi belum tersedia; konfirmasi kepada petugas desa.",
                    "Data simulasi ASIDA — bukan informasi resmi desa.",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO services (name, description, category, requirements, steps, source, is_demo, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                [(*service, now) for service in demo_services],
            )


init_db()


# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================
def rows_services() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM services WHERE active = 1 ORDER BY name").fetchall()
        return [dict(row) for row in rows]


def log_activity(intent: str, action: str, actor: str = "Masyarakat") -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO logs (intent, action, actor, created_at) VALUES (?, ?, ?, ?)",
            (intent, action, actor, datetime.now().isoformat(timespec="seconds")),
        )


def is_greeting(message: str) -> bool:
    cleaned = re.sub(r"[^\w\s']", "", message).strip().lower()
    words = cleaned.split()
    return 0 < len(words) <= 3 and any(word in GREETING_WORDS for word in words)


def require_admin(authorization: str | None) -> bool:
    token = (authorization or "").replace("Bearer ", "").strip()
    now_utc = datetime.now(timezone.utc)
    if token not in TOKENS or TOKENS[token] < now_utc:
        raise HTTPException(status_code=401, detail="Sesi admin tidak valid. Silakan login kembali.")
    return True


# ==========================================
# 3. PYDANTIC SCHEMAS
# ==========================================
class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class DraftInput(BaseModel):
    applicant_name: str = Field(min_length=2, max_length=100)
    contact: str = Field(default="", max_length=80)
    service_id: int
    details: str = Field(min_length=5, max_length=2000)


class LoginInput(BaseModel):
    username: str
    password: str


class ServiceInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=5, max_length=2000)
    category: str = Field(default="Umum", max_length=80)
    requirements: str = Field(default="", max_length=3000)
    steps: str = Field(default="", max_length=3000)
    source: str = Field(default="Diperbarui oleh admin", max_length=300)
    is_demo: bool = False


# ==========================================
# 4. ENDPOINT HALAMAN & LAYANAN PUBLIK
# ==========================================
@app.get("/")
def home():
    return FileResponse(BASE / "frontend" / "index.html")


@app.get("/admin")
def admin_page():
    return FileResponse(BASE / "frontend" / "admin.html")


@app.get("/api/services")
def get_services():
    return rows_services()


@app.post("/api/chat")
async def chat(payload: ChatInput):
    user_msg = payload.message.strip()

    # Penanganan sapaan awal agar lebih ramah dan manusiawi
    if is_greeting(user_msg):
        reply = (
            "Halo! Selamat datang di ASIDA (Asisten Cerdas Desa) 👋\n\n"
            "Ada yang bisa saya bantu hari ini? Anda bisa menanyakan syarat atau alur pengurusan surat "
            "(seperti Surat Keterangan Domisili, SKU, SKTM, atau Pengantar SKCK), "
            "dan saya juga bisa membantu menyiapkan draf pengajuan awalnya."
        )
        meta = {"intent": "greeting", "mode": "friendly_greeting"}
        log_activity(meta["intent"], f"Chat: {user_msg[:120]}")
        return {"reply": reply, "meta": meta}

    services = rows_services()
    reply, meta = await answer(user_msg, services)
    log_activity(meta.get("intent", "chat"), f"Chat: {user_msg[:120]}")
    return {"reply": reply, "meta": meta}


@app.post("/api/applications/draft")
def create_draft(payload: DraftInput):
    with connect() as conn:
        service = conn.execute(
            "SELECT id FROM services WHERE id = ? AND active = 1",
            (payload.service_id,),
        ).fetchone()
        if not service:
            raise HTTPException(status_code=404, detail="Layanan tidak ditemukan.")

        cur = conn.execute(
            """
            INSERT INTO applications (applicant_name, contact, service_id, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.applicant_name,
                payload.contact,
                payload.service_id,
                payload.details,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        app_id = cur.lastrowid

    log_activity("application", f"Draf pengajuan #{app_id} dibuat")
    return {
        "ok": True,
        "id": app_id,
        "message": "Draf awal tersimpan. Ini belum merupakan persetujuan atau surat resmi.",
    }


# ==========================================
# 5. ENDPOINT ADMIN & PEMERIKSAAN PETUGAS
# ==========================================
@app.post("/api/admin/login")
def admin_login(payload: LoginInput):
    username = os.getenv("ADMIN_USERNAME", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "").strip()
    if not username or not password:
        raise HTTPException(status_code=503, detail="Konfigurasi admin belum lengkap.")

    valid_user = secrets.compare_digest(payload.username, username)
    valid_pass = secrets.compare_digest(payload.password, password)
    if not valid_user or not valid_pass:
        raise HTTPException(status_code=401, detail="Username atau password salah.")

    token = secrets.token_urlsafe(32)
    TOKENS[token] = datetime.now(timezone.utc) + timedelta(hours=4)
    return {"token": token}


@app.get("/api/admin/applications")
def admin_applications(authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        rows = conn.execute("""
            SELECT a.*, s.name AS service_name
            FROM applications a
            LEFT JOIN services s ON s.id = a.service_id
            ORDER BY a.id DESC
        """).fetchall()
        return [dict(row) for row in rows]


@app.get("/api/admin/logs")
def admin_logs(authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        rows = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 100").fetchall()
        return [dict(row) for row in rows]


@app.get("/api/admin/services")
def admin_services(authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        rows = conn.execute("SELECT * FROM services ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]


@app.post("/api/admin/services")
def add_service(payload: ServiceInput, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO services (name, description, category, requirements, steps, source, is_demo, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.description,
                payload.category,
                payload.requirements,
                payload.steps,
                payload.source,
                int(payload.is_demo),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
    log_activity("admin", f"Layanan baru ditambahkan: {payload.name}", "Admin")
    return {"ok": True, "id": cur.lastrowid}


@app.put("/api/admin/services/{service_id}")
def update_service(service_id: int, payload: ServiceInput, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        cur = conn.execute(
            """
            UPDATE services
            SET name = ?, description = ?, category = ?, requirements = ?, steps = ?, source = ?, is_demo = ?
            WHERE id = ?
            """,
            (
                payload.name,
                payload.description,
                payload.category,
                payload.requirements,
                payload.steps,
                payload.source,
                int(payload.is_demo),
                service_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Layanan tidak ditemukan.")
    log_activity("admin", f"Layanan #{service_id} diperbarui: {payload.name}", "Admin")
    return {"ok": True}


@app.delete("/api/admin/services/{service_id}")
def delete_service(service_id: int, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with connect() as conn:
        cur = conn.execute("DELETE FROM services WHERE id = ?", (service_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Layanan tidak ditemukan.")
    log_activity("admin", f"Layanan #{service_id} dihapus", "Admin")
    return {"ok": True}


@app.patch("/api/admin/applications/{app_id}")
def update_application(app_id: int, status: str, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    allowed_statuses = [
        "Menunggu pemeriksaan petugas",
        "Sedang diperiksa petugas",
        "Perlu dilengkapi",
        "Selesai diperiksa",
        "Ditolak petugas",
    ]
    if status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Status tidak diizinkan.")

    with connect() as conn:
        cur = conn.execute("UPDATE applications SET status = ? WHERE id = ?", (status, app_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Draf tidak ditemukan.")

    log_activity("review", f"Status draf #{app_id} diubah menjadi {status}", "Admin")
    return {"ok": True}