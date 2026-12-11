import csv
import sqlite3
import httpx
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "asida.db"
CSV_WILAYAH = BASE_DIR / "data" / "wilayah_bekasi_lengkap.csv"

# Kode Wilayah Kemendagri: 32.16 = Kabupaten Bekasi, 32.75 = Kota Bekasi
REGENCIES = {
    "32.16": "Kabupaten Bekasi",
    "32.75": "Kota Bekasi",
}
BASE_API = "https://wilayah.id/api"

LAYANAN_BEKASI = [
    (
        "Surat Keterangan Domisili (SKD)",
        "Layanan pembuatan surat keterangan tempat tinggal sementara maupun tetap bagi warga di seluruh desa/kelurahan wilayah Bekasi.",
        "Surat keterangan",
        "1. Fotokopi KTP-el pemohon; 2. Fotokopi Kartu Keluarga (KK); 3. Surat Pengantar dari RT dan RW setempat; 4. Pas foto 3x4 (2 lembar) bagi warga pendatang.",
        "1. Minta surat pengantar di tingkat RT dan RW setempat; 2. Bawa berkas ke loket pelayanan Kantor Desa/Kelurahan di wilayah Bekasi; 3. Petugas memverifikasi berkas dan mencetak SKD; 4. Penandatanganan oleh Kepala Desa/Lurah.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
    (
        "Surat Keterangan Usaha (SKU)",
        "Surat keterangan resmi dari desa/kelurahan sebagai bukti legalitas domisili usaha mikro/kecil di wilayah Bekasi untuk keperluan perbankan atau izin NIB.",
        "Surat keterangan",
        "1. Fotokopi KTP-el pemilik usaha; 2. Fotokopi Kartu Keluarga (KK); 3. Surat Pengantar RT/RW; 4. Foto lokasi/tempat usaha; 5. Bukti lunas PBB tahun berjalan.",
        "1. Siapkan berkas persyaratan dan foto tempat usaha; 2. Ajukan draf awal di ASIDA atau datang ke kantor desa/kelurahan; 3. Verifikasi berkas oleh Kasi Pemerintahan/Ekonomi; 4. Penerbitan SKU oleh Kepala Desa/Lurah.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
    (
        "Surat Keterangan Tidak Mampu (SKTM)",
        "Surat keterangan bagi warga prasejahtera di wilayah Bekasi sebagai syarat keringanan biaya pendidikan (KIP/Beasiswa) atau layanan kesehatan.",
        "Surat keterangan",
        "1. Fotokopi KTP-el dan KK pemohon; 2. Surat Pengantar RT/RW; 3. Surat pernyataan tidak mampu bermeterai Rp10.000.",
        "1. Urus surat pengantar RT/RW; 2. Serahkan berkas ke bagian Kesejahteraan Rakyat (Kesra) Desa/Kelurahan; 3. Validasi data DTKS oleh operator; 4. Penerbitan surat pengantar SKTM.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
    (
        "Surat Pengantar SKCK",
        "Surat pengantar tingkat desa/kelurahan sebagai syarat pembuatan SKCK di Polsek setempat atau Polres Metro Bekasi / Polres Metro Bekasi Kota.",
        "Surat pengantar",
        "1. Fotokopi KTP-el; 2. Fotokopi Kartu Keluarga (KK); 3. Fotokopi Akta Kelahiran/Ijazah terakhir; 4. Surat Pengantar RT/RW.",
        "1. Minta surat pengantar dari RT/RW; 2. Bawa berkas ke loket administrasi Kantor Desa/Kelurahan; 3. Petugas menerbitkan surat pengantar; 4. Bawa surat pengantar ke Polsek setempat atau Polres Metro Bekasi.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
    (
        "Surat Pengantar Pembuatan KTP-el & KK",
        "Layanan pengantar administrasi kependudukan desa/kelurahan sebelum perekaman atau pencetakan di Kecamatan / Disdukcapil Bekasi.",
        "Administrasi",
        "1. Surat Pengantar RT/RW; 2. Fotokopi KK lama; 3. Surat Keterangan Kehilangan dari Kepolisian (jika hilang); 4. Fotokopi Buku Nikah/Akta Kelahiran (untuk KK baru).",
        "1. Lengkapi berkas permohonan; 2. Verifikasi berkas oleh operator kependudukan di Kantor Desa/Kelurahan; 3. Penerbitan formulir F-1.01/F-1.02; 4. Bawa berkas ke Kecamatan atau Disdukcapil Bekasi.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
    (
        "Surat Keterangan Kematian",
        "Pencatatan dan penerbitan surat keterangan kematian warga sebagai dasar pengurusan Akta Kematian di Disdukcapil Kabupaten/Kota Bekasi.",
        "Surat keterangan",
        "1. Surat Keterangan Kematian dari RS/Puskesmas/Bidan (jika meninggal di faskes); 2. Surat Pengantar RT/RW; 3. KTP-el dan KK asli almarhum/almarhumah; 4. Fotokopi KTP-el pelapor dan 2 saksi.",
        "1. Pelapor membawa berkas ke Kantor Desa/Kelurahan maksimal 30 hari sejak kejadian; 2. Verifikasi data kependudukan; 3. Penerbitan Surat Keterangan Kematian (Formulir F-2.01); 4. Pengajuan Akta Kematian ke Disdukcapil Bekasi.",
        "Standar Pelayanan Administrasi Desa/Kelurahan Wilayah Bekasi (Simulasi Terstruktur)",
        1,
        1,
    ),
]


def fetch_and_seed_all_bekasi():
    CSV_WILAYAH.parent.mkdir(parents=True, exist_ok=True)
    semua_desa = []

    print("[1/3] Mengambil daftar seluruh kecamatan & desa/kelurahan se-Bekasi...")
    with httpx.Client(timeout=20.0) as client:
        for reg_code, reg_name in REGENCIES.items():
            res_kec = client.get(f"{BASE_API}/districts/{reg_code}.json")
            res_kec.raise_for_status()
            kecamatan_list = res_kec.json().get("data", [])

            for kec in kecamatan_list:
                kode_kec = kec["code"]
                nama_kec = kec["name"]
                res_desa = client.get(f"{BASE_API}/villages/{kode_kec}.json")
                res_desa.raise_for_status()
                desa_list = res_desa.json().get("data", [])

                for desa in desa_list:
                    semua_desa.append({
                        "kode_wilayah": reg_code,
                        "wilayah": reg_name,
                        "kode_kecamatan": kode_kec,
                        "kecamatan": nama_kec,
                        "kode_desa": desa["code"],
                        "nama_desa": desa["name"],
                    })

    # Simpan ke CSV
    with open(CSV_WILAYAH, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["kode_wilayah", "wilayah", "kode_kecamatan", "kecamatan", "kode_desa", "nama_desa"],
        )
        writer.writeheader()
        writer.writerows(semua_desa)
    print(f"[2/3] Tersimpan {len(semua_desa)} desa/kelurahan se-Bekasi di {CSV_WILAYAH.name}")

    # Simpan ke database SQLite asida.db
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS villages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_wilayah TEXT,
            wilayah TEXT,
            kode_kecamatan TEXT,
            kecamatan TEXT,
            kode_desa TEXT,
            nama_desa TEXT
        )
    """)
    cur.execute("DELETE FROM villages")
    cur.executemany(
        """
        INSERT INTO villages (kode_wilayah, wilayah, kode_kecamatan, kecamatan, kode_desa, nama_desa)
        VALUES (:kode_wilayah, :wilayah, :kode_kecamatan, :kecamatan, :kode_desa, :nama_desa)
        """,
        semua_desa,
    )

    cur.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT,
            requirements TEXT,
            steps TEXT,
            source TEXT,
            is_demo INTEGER DEFAULT 1,
            active INTEGER DEFAULT 1,
            created_at TEXT
        )
    """)
    cur.execute("DELETE FROM services")
    cur.executemany(
        """
        INSERT INTO services (name, description, category, requirements, steps, source, is_demo, active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [(*item, now_iso) for item in LAYANAN_BEKASI],
    )

    conn.commit()
    conn.close()
    print(f"[3/3] Database {DB_PATH.name} berhasil diperbarui dengan {len(semua_desa)} desa/kelurahan & {len(LAYANAN_BEKASI)} layanan Bekasi!")


if __name__ == "__main__":
    fetch_and_seed_all_bekasi()