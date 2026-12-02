# Deploy CodeGuard dari Windows

Satu proyek Vercel melayani React di / dan FastAPI di /api. Vercel Queues mengirim ID run ke subscriber privat. PostgreSQL Supabase menyimpan pengguna, kode, dan hasil. ZIP di atas 4 MiB menggunakan Supabase Storage. Login aplikasi memakai JWT CodeGuard.

## Siapkan Supabase

1. Buat proyek khusus CodeGuard di https://supabase.com/dashboard/new. Catat Project URL. Simpan database password.
2. Sebelum migrasi, nonaktifkan **Data API** di pengaturan proyek. Semua akses tabel aplikasi melewati FastAPI dan aturan akses kelasnya.
3. Di **Connect**, pilih **Session pooler**. Salin host, port (biasanya 5432), serta username lengkap termasuk project ref.
4. Di Storage buat bucket privat bernama **codeguard-uploads**. Tetapkan batas file 8 MiB dan MIME application/zip. Arsip yang sudah dibaca dihapus. Arsip yang ditinggalkan sebelum analisis bisa dibersihkan dari bucket.
5. Ambil server-side **service_role** dari Project Settings → API Keys. Simpan password, key, dan JWT secret di pengelola rahasia. Jika pooler membutuhkan CA khusus, unduh sertifikat Supabase dari dashboard.

## Hubungkan dan migrasikan

Jalankan dari root di PowerShell. CLI Vercel workspace tersedia di .local/vercel-cli. Untuk pemasangan baru jalankan npm install --prefix .local/vercel-cli --cache .local/npm-cache vercel. Gunakan --global-config .local/vercel-auth di setiap perintah CLI.

```powershell
$vc = '.\.local\vercel-cli\node_modules\.bin\vercel.cmd'
& $vc login --global-config .local/vercel-auth
& $vc link --global-config .local/vercel-auth
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe scripts/configure_cloud.py
```

Pilih akun dan proyek Vercel khusus CodeGuard dengan root direktori saat ini. Aktifkan Fluid Compute dan system environment variables. Tempatkan Functions dekat region database serta gunakan durasi 300 detik bila tersedia. Skrip konfigurasi meminta kredensial melalui terminal, menerapkan migrasi di database tujuan, menawarkan pembuatan admin pertama, dan memasang environment **production**. Buat lingkungan Supabase terpisah bila memerlukan preview berisi data. Gunakan sekret JWT yang sama setiap kali menjalankan ulang konfigurasi.

## Publikasikan dan verifikasi

```powershell
& $vc deploy --prod --global-config .local/vercel-auth
```

Buka alamat produksi, lalu /api/health. Harapkan HTTP 200 dan status ok. Login sebagai admin, buat dosen, kelas, dan tugas. Unggah ZIP dua mahasiswa dan tunggu SUCCEEDED. Buka diff serta unduh CSV. Uji juga ZIP 4–8 MiB untuk jalur Storage dan periksa bahwa objeknya terhapus. Jalankan uji 100 submission di lingkungan validasi sebelum menyatakan target lima menit tercapai di cloud.

[Routing Vercel Services](https://vercel.com/docs/services/routing) · [Vercel Queues Python](https://vercel.com/docs/queues/python-sdk) · [Supabase Session Pooler](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Supabase Storage](https://supabase.com/docs/guides/storage/uploads/standard-uploads)

