# Progres CodeGuard

## Fase 5 · Selesai pada 1 Desember 2026

Semua fase implementasi selesai. Dalam uji lokal dari unggah hingga hasil lengkap terbaca, ketiga bahasa memenuhi target kurang dari lima menit untuk **100 submission × 500 baris kode**.

### Pengukuran k6

Setiap sampel memakai satu virtual user, satu ZIP, dan tugas tanpa template. Timer mulai sebelum POST dan berhenti setelah status sukses, pengambilan heatmap dan daftar pasangan, serta pemeriksaan konsistensi. Login dan pembuatan ZIP berada di luar timer. Setiap file memiliki 500 baris dan lima keluarga ekspresi terwakili di setiap batch.

| Bahasa | Ulangan 1 (detik) | Ulangan 2 (detik) | Ulangan 3 (detik) | Median (detik) |
| --- | ---: | ---: | ---: | ---: |
| Python | 10,456 | 10,412 | 9,418 | 10,412 |
| Java | 18,441 | 19,447 | 19,478 | 19,447 |
| C++ | 18,453 | 19,492 | 19,440 | 19,440 |

Seluruh ulangan pada tabel melewati Caddy → FastAPI → Redis/Celery → PostgreSQL di host Windows 11, Ryzen 7 5800H (16 prosesor logis), RAM terdeteksi 13,86 GiB, worker Celery solo dan k6 v1.4.2. Semua pemeriksaan lulus, 0% permintaan HTTP gagal. Nilai diambil dari metrik `batch_end_to_end_ms.max` setiap eksekusi. Ringkasan mentah ada di `.local/load/proxy-{ulangan}-{bahasa}.json` pada workspace verifikasi.

Satu pengujian pendahuluan per bahasa langsung ke API mencatat 9,483 detik (Python), 19,545 detik (Java), dan 21,456 detik (C++). Pemeriksaan independen atas **12 run** di PostgreSQL menemukan status `SUCCEEDED`, 100 submission masing-masing 500 baris, dan 4.950 pasangan pada setiap run. Pengujian negatif dengan bahasa tugas yang keliru menghasilkan exit code gagal sebelum upload. Angka ini berlaku untuk data sintetis dan satu batch aktif pada host tersebut.

### File yang dibuat atau diperbarui

| File | Isi |
| --- | --- |
| `scripts/make_load_batch.py` | Generator ZIP deterministik untuk Python, Java, C++. Hasil lokal berada di `.local/load/`. |
| `scripts/load_test.js` | Skenario k6 untuk login/token, validasi tugas, upload, polling, pembacaan hasil, validasi matriks dan threshold waktu. |
| `README.md` | Setup lokal, alur peran, arsitektur, pengujian yang dapat diulang, deployment Ubuntu, cadangan dan pembaruan. |
| `docker-compose.vps.yml`, `frontend/Caddyfile`, `frontend/Dockerfile` | Overlay VPS, stage produksi untuk aset statis dan HTTPS, serta stage preview lokal. |
| `.env.example`, `.gitignore`, `docs/ARCHITECTURE.md`, `PROGRESS.md` | Konfigurasi domain opsional, pengecualian sertifikat dari Git, arsitektur deployment dan bukti fase. |

### Pemeriksaan akhir dan cara menjalankan

- **48 tes pytest lulus**, termasuk integrasi PostgreSQL/Redis/Celery. Coverage engine **99,29%**. Satu peringatan deprekasi berasal dari Starlette TestClient/AnyIO. Pemeriksaan dependensi Python, lint generator, konsistensi skema Alembic, dan build produksi React/TypeScript lulus.
- Compose lokal dan gabungan konfigurasi VPS lulus `config -q`. Model gabungan hanya menerbitkan port TCP 80 dan 443. Caddy v2.10.2 menerima konfigurasi hostname HTTPS. Uji HTTP loopback terhadap Caddy berhasil untuk halaman utama, deep link SPA, aset JS, aset yang hilang, health API dan endpoint yang mewajibkan login.
- Docker daemon dan VPS publik tidak tersedia di host verifikasi. Image kontainer, penerbitan sertifikat publik dan performa pada VPS tujuan masih perlu diverifikasi saat deployment. Evaluasi precision/recall pada data mahasiswa nyata dan UAT tetap memerlukan data serta peserta dari pengampu.
- **Menjalankan aplikasi:** dari root jalankan `python scripts/init_env.py`, `docker compose up --build -d`, lalu `docker compose exec api python -m app.bootstrap` pada instalasi baru. **Mengulang k6:** buat fixture dengan `python scripts/make_load_batch.py PYTHON`, isi variabel akun dan tugas uji, lalu jalankan `k6 run scripts/load_test.js`. Perintah untuk PowerShell, Bash, dan deployment VPS ada di [README](README.md).

## Fase 4 · Selesai pada 1 Desember 2026

Antarmuka React sudah menggunakan API Fase 3. Admin mengelola akun, dosen mengelola kelas, asisten dan tugas, sedangkan asisten membuka kelas yang ditugaskan dan mengunggah submission. Hasil analisis dapat ditinjau melalui peringkat, heatmap, perbandingan kode dan ekspor sesuai ambang aktif.

### File yang dibuat atau diperbarui

| Lokasi | Isi |
| --- | --- |
| `frontend/src/main.tsx`, `Login.tsx`, `Admin.tsx` | Rute aplikasi, login/logout, halaman sesuai peran, manajemen pengguna dan ringkasan sistem. Token disimpan di session storage tab dan cache data dibersihkan saat sesi berganti. |
| `frontend/src/Courses.tsx`, `TaskPage.tsx` | Pencarian kelas, CRUD kelas dan tugas, penugasan asisten, template, unggah ZIP, status serta riwayat batch. |
| `frontend/src/Analysis.tsx`, `Diff.tsx` | Polling, slider threshold, peringkat berhalaman, matriks dengan kontrol baris/kolom, unduhan PDF/CSV, dua panel Prism, pemilihan file dan navigasi rentang cocok. Untuk file di atas 100.000 karakter, panel menampilkan teks biasa dengan nomor dan sorotan baris agar browser tetap responsif. |
| `frontend/src/data.ts`, `ui.tsx`, `style.css` | Tipe respons, klien HTTP, kueri, formulir, dialog, status layanan dan tata letak responsif. |
| `frontend/index.html`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json` | Konfigurasi build dan dependensi, termasuk Tailwind, Lucide, PrismJS serta font yang dilayani lokal. |
| `docs/ARCHITECTURE.md`, `PROGRESS.md` | Arsitektur frontend, hasil verifikasi dan cara menjalankan. |

### Hasil verifikasi

| Pemeriksaan | Hasil lokal |
| --- | --- |
| Instalasi bersih dan build | `npm ci` dan `npm run build` lulus dengan Node.js 24. TypeScript selesai tanpa error dan Vite menghasilkan aset di `frontend/dist/`. Rollup memberikan pemberitahuan direktif React Server Components pada dependensi untuk bundle browser. |
| Alur melalui browser | Microsoft Edge menjalankan hasil build Vite terhadap FastAPI, database PostgreSQL uji, Redis dan worker Celery native. Admin membuat akun, dosen membuat kelas/tugas, menugaskan asisten dan mengunggah template. Asisten mengunggah ZIP, melihat status akhir, serta mengunduh CSV/PDF. |
| Analisis dan diff | Pasangan Python dengan perubahan nama dan komentar dapat dibuka dari heatmap. Slider mengubah daftar dan filter dipertahankan setelah kembali dari diff. Diff Java dan C++ memuat syntax highlighting, rentang cocok dan pilihan file kedua. Matriks 12 mahasiswa dapat dibuka pada kelompok kolom kedua. |
| Sesi dan tata letak | Token tidak valid mengembalikan pengguna ke login. Deep link diff dapat dimuat ulang. Tampilan 1440 × 900 dan 390 × 844 diperiksa; panel perbandingan bersisian pada desktop dan tersusun vertikal di layar sempit. |

### Menjalankan dari root

Untuk stack Compose, jalankan `python scripts/init_env.py` lalu `docker compose up --build -d` dan buka [CodeGuard](http://localhost:5173). Jika instalasi baru, buat admin pertama dengan `docker compose exec api python -m app.bootstrap`. Panduan akun dan layanan tersedia di [dokumen API](docs/API.md).

Untuk mengulang build dan menjalankan frontend terhadap backend lokal yang sudah aktif:

```powershell
$env:NPM_CONFIG_CACHE = Join-Path (Get-Location) '.local/npm-cache'
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
$env:API_ORIGIN = 'http://127.0.0.1:8000'
npm.cmd --prefix frontend run preview -- --host 127.0.0.1 --port 5173
```

Pratinjau sesi verifikasi memakai database uji terpisah. Kredensial dosen untuk pratinjau ini tersimpan hanya di `.local/pratinjau-fase4.txt`, yang diabaikan Git. Kredensial tersebut berlaku untuk proses lokal sesi ini.

## Fase 3 · Selesai pada 1 Desember 2026

FastAPI, PostgreSQL, Redis, dan worker Celery sudah terhubung. Login, otorisasi per kelas, manajemen akun/kelas/tugas, unggah ZIP dan template, hasil perbandingan, heatmap serta ekspor CSV/PDF tersedia melalui API.

### File yang dibuat atau diperbarui

| Area | File |
| --- | --- |
| Autentikasi, akun, dan kelas | `backend/app/access.py`, `accounts.py`, `bootstrap.py`, `courses.py` |
| Upload, antrean, hasil dan ekspor | `backend/app/uploads.py`, `jobs.py`, `analysis_api.py`, `reports.py`, serta pembaruan `main.py` dan `worker.py` |
| Skema dan konfigurasi | `backend/app/models.py`, `backend/alembic/versions/0002_api.py`, `backend/requirements.txt`, `backend/requirements-test.txt`, `.env.example`, `scripts/init_env.py`, `docker-compose.yml`. Skrip menambahkan secret JWT acak pada konfigurasi lokal dari Fase 1. |
| Tes dan dokumentasi | `backend/tests/test_api.py`, `backend/tests/test_uploads.py`, `docs/API.md`, `docs/ARCHITECTURE.md`, `PROGRESS.md` |

### Hasil verifikasi

| Pemeriksaan | Hasil lokal |
| --- | --- |
| Suite lengkap | **48 tes lulus** dengan PostgreSQL 16.16 dan Redis 7.4.2. Worker Celery memakai pool solo dalam proses pengujian dan mengonsumsi pesan sungguhan dari Redis. Coverage engine **99,29%**. Starlette TestClient mengeluarkan satu peringatan deprekasi AnyIO. |
| Autentikasi dan isolasi | Bootstrap admin, token kedaluwarsa, penggantian password, penonaktifan akun, CRUD, pencabutan asisten, serta penolakan akses dosen lain ke status, diff dan ekspor lulus. |
| Upload dan hasil | Ketiga bahasa berhasil diproses, termasuk input multifile, template, sumber dengan kesalahan sintaks, penolakan arsip/ekstensi/path/ukuran yang tidak valid, dan ekspor dengan threshold. PDF dari endpoint dibaca dan diperiksa secara visual. |
| Antrean dan konsistensi | Pengujian menyimulasikan satu periode kegagalan publikasi, lalu memproses 100 submission pendek menjadi **4.950 pasangan** dan matriks 100 × 100. Pengiriman ulang run yang selesai tidak menggandakan hasil. Pengujian beban dengan k6 dan file 500 baris dijadwalkan pada Fase 5. |
| Migrasi dan konfigurasi | Alembic `0002 (head)`, pemeriksaan kesesuaian skema, skrip verifikasi constraint, `pip check`, Ruff dan validasi Compose lulus. Docker Engine belum tersedia pada host ini sehingga startup stack dalam kontainer belum diuji. |

### Menjalankan Fase 3

Dari root, jalankan `python scripts/init_env.py`, `docker compose up --build -d`, lalu `docker compose exec api python -m app.bootstrap` untuk admin pertama. Lihat [panduan API](docs/API.md) untuk format upload, endpoint, peran, dan status run. [Swagger UI](http://localhost:8000/docs) tersedia melalui port API.

Untuk mengulang seluruh suite, pasang dependensi uji dengan instruksi virtualenv Fase 2. Sediakan PostgreSQL uji, role dengan izin membuat database, serta Redis uji yang dapat dijangkau dari host. Contoh berikut memakai port lokal sesi verifikasi; sesuaikan dengan layanan uji yang tersedia.

```powershell
$env:CODEGUARD_INTEGRATION = '1'
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = '59437'
$env:POSTGRES_USER = 'cgtest'
$env:POSTGRES_PASSWORD = Read-Host 'Kata sandi PostgreSQL uji' -MaskInput
$env:CODEGUARD_TEST_REDIS_URL = 'redis://127.0.0.1:59440/3'
.\.venv\Scripts\python.exe -m pytest -q
```

Fixture membuat database dan antrean bernama unik, menjalankan migrasi serta bootstrap, lalu menghapus database ujinya setelah selesai. Tanpa `CODEGUARD_INTEGRATION=1`, pytest menjalankan unit test dan menandai tes integrasi sebagai dilewati.

## Fase 2 · Selesai pada 1 Desember 2026

Engine memproses Python, Java, dan C++ langsung dari teks. Pengujian berjalan mandiri di workspace menggunakan Python 3.13.7.

### File yang dibuat atau diperbarui

| Lokasi | Perubahan |
| --- | --- |
| `backend/app/engine/` | `tokenizer.py` memetakan AST ke token dan koordinat asli. `winnowing.py` menghitung rolling hash dan memilih fingerprint. `similarity.py` membandingkan submission, mengecualikan template, dan menghasilkan interval per pasangan file. `__init__.py` mengekspor antarmuka engine. |
| `backend/tests/` | `test_tokenizer.py`, `test_winnowing.py`, dan `test_similarity.py` menguji parser, algoritma, dan perbandingan batch. |
| `backend/tests/fixtures/` | Folder `python/`, `java/`, `cpp/` masing-masing berisi `original`, `identical`, `renamed`, dan `different` dengan ekstensi bahasa terkait. Folder `template/` berisi `starter.py`, `average.py`, dan `reverse.py`. |
| Konfigurasi dan desain | `backend/requirements.txt` menambahkan binding serta tiga grammar. `backend/requirements-test.txt` dan `pytest.ini` menyediakan pengujian dan ambang coverage 70%. `docs/ARCHITECTURE.md` mendokumentasikan formula skor, perilaku input pendek, koordinat, dan bentuk hasil. |

### Hasil verifikasi

| Pemeriksaan | Hasil lokal |
| --- | --- |
| `python -m pytest` | **32 tes lulus**, coverage modul engine **99,29%** termasuk cabang. Seluruh statement tercakup. |
| Dependensi dan lint | `pip check` dan Ruff pada engine serta modul tes lulus. |
| Fixture berlabel, threshold 50% | Pada 18 pasangan di ketiga bahasa terdapat 9 true positive dan 9 true negative, dengan precision dan recall masing-masing 100% pada sampel ini. Evaluasi penerimaan charter masih memerlukan dataset tugas mahasiswa berlabel yang representatif. |
| Template dan interval | Skor dua tugas Python yang memakai starter sama turun dari 71,43% menjadi 27,27%. Pasangan yang hanya berisi template menghasilkan 0,00% dan tidak memiliki interval. Solusi identik yang disertakan di file terpisah tetap terdeteksi. |
| Uji waktu engine di memori | 100 submission Python sintetis × 500 baris menghasilkan seluruh 4.950 pasangan dalam **31,94 detik** pada host lokal. Input berisi penjumlahan berulang dengan indeks berbeda. Waktu unggah, antrean dan penulisan ke PostgreSQL akan diukur melalui k6 pada Fase 5. |

### Mengulangi pengujian dari root proyek

```powershell
New-Item -ItemType Directory -Force .local/tmp, .local/pip-cache | Out-Null
$env:TEMP = (Resolve-Path .local/tmp).Path
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = (Resolve-Path .local/pip-cache).Path
if (!(Test-Path .venv/Scripts/python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-test.txt
.\.venv\Scripts\python.exe -m pytest
```

Contoh pemakaian dari direktori `backend/` dengan lingkungan Python proyek:

```python
from app.engine import analyze_batch

submissions = {
    12: {"main.py": "def square(x):\n    return x * x\n"},
    25: {"solusi.py": "def kuadrat(n):\n    return n * n\n"},
}
pair = next(analyze_batch("PYTHON", submissions))
print(pair.left_id, pair.right_id, pair.score)  # 12 25 100.00
```

## Fase 1 · Selesai pada 1 Desember 2026

Fondasi layanan dan skema database selesai diverifikasi sebelum pengembangan engine.

### File yang dibuat

| Area | File relatif terhadap root | Isi |
| --- | --- | --- |
| Workspace | `.gitignore`, `.env.example`, `docker-compose.yml`, `PROGRESS.md` | Isolasi artefak, konfigurasi layanan, dan catatan verifikasi. |
| Desain | `docs/ARCHITECTURE.md` | ERD, batas akses, aliran data, kontrak interval, acuan charter halaman 2–3. |
| Backend | `backend/Dockerfile`, `backend/.dockerignore`, `backend/requirements.txt` | Image API/worker dengan dependensi Python. |
| Aplikasi | `backend/app/__init__.py`, `db.py`, `models.py`, `main.py`, `worker.py`, dan `backend/app/engine/__init__.py` | Model tujuh tabel, sesi SQLAlchemy async, pemeriksaan kesehatan HTTP, aplikasi Celery dan paket engine. |
| Migrasi | `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial_schema.py` | Migrasi online/offline serta revisi awal dengan upgrade dan downgrade. |
| Penyimpanan | `backend/storage/temp/.gitkeep`, `backend/storage/uploads/.gitkeep` | Direktori kerja privat; isi runtime diabaikan Git. |
| Frontend | `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/style.css` | React + TypeScript, halaman status dengan tombol periksa ulang, proxy API, build Vite. |
| Skrip | `scripts/init_env.py`, `scripts/verify_schema.py` | Membuat `.env` lokal dengan kata sandi acak dan menguji constraint di PostgreSQL. |

File lokal `.env` sudah dibuat. Lingkungan Python, modul npm, hasil build, cache dan alat verifikasi ada di workspace dan diabaikan Git.

### Verifikasi lokal

| Pemeriksaan | Hasil |
| --- | --- |
| Docker Compose v2.39.4, `config -q` dan `config --services` | Lulus. Lima layanan aplikasi beserta job migrasi dikenali dan konfigurasi terinterpolasi dengan benar. |
| Alembic di PostgreSQL 16.16, Python 3.13 | Lulus. Siklus `upgrade head → downgrade base → upgrade head`. `current` melaporkan `0001 (head)` dan `check` melaporkan tidak ada perubahan model tertunda. |
| `scripts/verify_schema.py` | Lulus. Tujuh tabel terdeteksi. Penulisan data valid dan cascade kelas berhasil. Database menolak pemilik/asisten yang salah peran, threshold/skor di luar rentang, pasangan diri sendiri, terbalik, duplikat, dan lintas run. Skrip melakukan rollback data uji. |
| Backend | `pip check`, impor FastAPI/Celery dan transport Redis, serta Ruff pada kode Python lulus. |
| Frontend | `npm ci` dan `npm run build` lulus, termasuk pemeriksaan TypeScript. |
| HTTP lokal | Halaman React hasil build, aset JavaScript, dan `/api/health` melalui proxy Vite ke FastAPI dengan PostgreSQL nyata memberikan HTTP 200. |
| Startup kontainer | Belum diuji. Compose CLI tersedia, tetapi endpoint Docker Engine pada Windows tidak ditemukan. Pemeriksaan HTTP dan database di atas menggunakan proses native. Koneksi worker ke broker Redis di dalam Compose belum diuji. |

Akurasi, coverage engine, dan performa batch merupakan kriteria fase berikutnya.

### Menjalankan dari root

Prasyarat untuk menjalankan stack adalah Docker Engine dengan Linux containers dan Docker Compose v2. Untuk membuat konfigurasi lokal pertama kali gunakan Python 3.11+ dan jalankan perintah berikut. Skrip mempertahankan konfigurasi lokal yang sudah ada.

```powershell
python scripts/init_env.py
docker compose config -q
docker compose up --build -d
docker compose ps -a
```

Buka [halaman status CodeGuard](http://localhost:5173) atau [pemeriksaan kesehatan API](http://localhost:8000/api/health). Jika port di `.env` diubah, sesuaikan alamatnya. Job `migrate` selesai dengan exit code 0 sebelum API menerima permintaan. Untuk menghentikan stack, jalankan `docker compose down`. Data PostgreSQL dan antrean tersimpan di bawah `backend/storage/`.

### Mengulang verifikasi di stack aktif

```powershell
docker compose exec api alembic current
docker compose exec api alembic check
docker compose run --rm --no-deps -v "./scripts:/verify:ro" -e PYTHONPATH=/app api python /verify/verify_schema.py
docker compose exec worker celery -A app.worker:celery inspect ping
```

Uji downgrade hanya pada database uji kosong/disposabel karena revisi awal menghapus tabel saat diturunkan. Untuk mengulangi build frontend di Windows dengan Node.js 24, jalankan dari root proyek:

```powershell
$env:NPM_CONFIG_CACHE = Join-Path (Get-Location) '.local/npm-cache'
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

## Redesign CodeGuardMu — 3 Desember 2026

Nama produk, favicon dan palet ruang kerja diperbarui di `frontend/index.html`, `frontend/src/brand-mark.svg` dan `frontend/src/{Login,main,ui}.tsx` serta `frontend/src/style.css`. Judul API dan identitas di laporan PDF diselaraskan di `backend/app/{main,reports}.py`.

Build frontend lulus. Suite pytest dengan PostgreSQL dan Redis lokal lulus 51 tes dengan coverage engine 99,29%. Uji Playwright lokal pada 1440 × 900 dan 390 × 844 mencakup login tiga peran, kelas, tugas, template, unggahan ZIP, polling, ambang melalui keyboard, heatmap, diff, PDF/CSV dan akses kembali melalui URL. Screenshot pasangan sebelum/sesudah tersimpan di workspace pengujian lokal. Untuk menjalankan aplikasi gunakan `docker compose up --build -d` dari root dan panduan akses di README.

## Revisi layout ruang kerja — 3 Desember 2026

Login disusun sebagai lembar horizontal, kelas sebagai indeks baris, tugas dan riwayat berbagi kolom utama, dan filter analisis berada di samping hasil pada desktop. Pada ponsel, bidang input dan filter disusun vertikal. Palet kertas, arang dan terakota diterapkan pada login, hasil, diff dan navigasi.

Build Vite/TypeScript dan 51 tes pytest lulus. Playwright menguji tiga peran, kelas, tugas, unggahan template/ZIP, heatmap, diff dan ekspor pada desktop serta ponsel menggunakan database lokal. Galeri perbandingan tersimpan di `.local/ui-test/redesign/revisi.html`.
