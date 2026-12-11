# ASIDA — Asisten Cerdas Desa

Website pelayanan administrasi desa berbasis AI Agent.

## Fitur
- Beranda responsif, katalog layanan, persyaratan, dan langkah pelayanan.
- Chatbot dengan alur Decision, Planning, Clarify, Execution, Scheduling, dan Tool Use.
- Basis pengetahuan lokal tanpa API key; mode LLM aktif jika API key dikonfigurasi.
- Formulir draf pengajuan awal.
- Dashboard warga dengan ringkasan layanan dan riwayat percakapan yang tersimpan di browser.
- Dashboard admin untuk melihat draf dan log serta menambah layanan.
- SQLite untuk penyimpanan lokal. Struktur dapat dikembangkan ke database produksi saat deployment.

## Menjalankan di Windows
1. Ekstrak ZIP.
2. Buka folder `asida` di VS Code.
3. Buat virtual environment:
   ```bash
   py -m venv .venv
   .venv\Scripts\activate
   ```
4. Install:
   ```bash
   pip install -r requirements.txt
   ```
5. Salin `.env.example` menjadi `.env`. Untuk mode AI berbasis API, isi `OPENAI_API_KEY`.
6. Jalankan:
   ```bash
   uvicorn backend.main:app --reload
   ```
7. Buka `http://127.0.0.1:8000`.

## Dashboard admin
Buka `http://127.0.0.1:8000/admin`

Atur `ADMIN_USERNAME` dan `ADMIN_PASSWORD` pada file `.env` sebelum menjalankan aplikasi. Jangan gunakan kredensial bawaan atau contoh pada server produksi.

## Catatan penting
- Jika katalog kosong, aplikasi membuat enam contoh layanan bertanda **Data simulasi**. Persyaratan dan alur pada contoh tersebut secara eksplisit belum tersedia dan tidak boleh dianggap resmi.
- Ganti atau lengkapi data simulasi dengan layanan, persyaratan, biaya, jadwal, dan sumber berdasarkan dokumen resmi desa sebelum publikasi.
- Riwayat chat dan ringkasan draf warga pada dashboard disimpan di browser perangkat ini; fitur tersebut bukan akun pengguna atau sinkronisasi lintas perangkat.
- ASIDA hanya memberi informasi dan membuat draf awal. Verifikasi, keputusan, dan penerbitan surat tetap kewenangan petugas desa.
- API key disimpan di backend melalui file `.env`, jangan pernah meletakkannya di JavaScript frontend.
- Untuk deployment produksi, gunakan HTTPS, autentikasi yang lebih kuat, pembatasan akses, backup, audit, dan database MySQL sesuai rancangan proposal.
