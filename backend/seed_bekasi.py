import csv
import sqlite3
from datetime import datetime
from pathlib import Path

# Path menuju database SQLite dan file CSV dataset
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "asida.db"
CSV_PATH = BASE_DIR / "data" / "dataset_desa_bekasi.csv"
ROOT_CSV_PATH = BASE_DIR / "dataset_desa_bekasi.csv"


def init_and_seed():
    csv_path = CSV_PATH if CSV_PATH.exists() else ROOT_CSV_PATH
    if not csv_path.exists():
        print(f"[ERROR] File dataset tidak ditemukan di: {CSV_PATH} atau {ROOT_CSV_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Pastikan tabel services sesuai skema ASIDA
    cursor.execute("""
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

    # Opsional: Bersihkan data dummy lama agar tidak duplikat
    cursor.execute("DELETE FROM services")
    print("[INFO] Data layanan lama dibersihkan.")

    # Baca CSV dan masukkan ke SQLite
    inserted_count = 0
    now_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    required_columns = {
        "name", "description", "category", "requirements",
        "steps", "source", "is_demo", "active",
    }

    with open(csv_path, mode="r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing_columns = required_columns - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(
                f"Kolom CSV wajib tidak ditemukan: {', '.join(sorted(missing_columns))}"
            )
        for row in reader:
            cursor.execute(
                """
                INSERT INTO services (
                    name, description, category, requirements, steps, source, is_demo, active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["name"].strip(),
                    row["description"].strip(),
                    row["category"].strip(),
                    row["requirements"].strip(),
                    row["steps"].strip(),
                    row["source"].strip(),
                    int(row.get("is_demo", 1)),
                    int(row.get("active", 1)),
                    now_iso,
                ),
            )
            inserted_count += 1

    # Catat ke audit/activity logs ASIDA
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT,
            action TEXT,
            actor TEXT,
            created_at TEXT
        )
    """)
    cursor.execute(
        "INSERT INTO logs (intent, action, actor, created_at) VALUES (?, ?, ?, ?)",
        (
            "seed_dataset",
            f"Import {inserted_count} layanan Desa Kabupaten Bekasi dari CSV",
            "System/Admin",
            now_iso,
        ),
    )

    conn.commit()
    conn.close()
    print(f"[SUKSES] Berhasil memasukkan {inserted_count} layanan desa Bekasi ke {DB_PATH.name}!")


if __name__ == "__main__":
    init_and_seed()