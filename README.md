# CodeGuard

CodeGuard membantu dosen dan asisten praktikum meninjau kemiripan kode **dalam satu tugas**. Unggah ZIP berisi submission Python, Java, atau C++, lalu periksa peringkat pasangan, matriks kemiripan, dan sorotan pada baris sumber. Skor membantu dosen memilih pasangan untuk ditinjau. Keputusan akademik tetap memerlukan pemeriksaan konteks.

## Menjalankan lokal

Siapkan Docker Engine dengan Linux containers, Docker Compose v2, dan Python 3.11+ untuk skrip konfigurasi. Jalankan dari root proyek. Di Ubuntu gunakan `python3` jika perintah Python bernama `python3`.

```sh
python scripts/init_env.py
docker compose config -q
docker compose up --build -d
docker compose ps -a
docker compose exec api python -m app.bootstrap
```

Skrip membuat `.env` lokal dengan kata sandi PostgreSQL dan secret JWT acak pada instalasi baru. Untuk konfigurasi manual, salin `.env.example` ke `.env`, isi `POSTGRES_PASSWORD` dan pilih `JWT_SECRET` acak minimal 32 byte. Pertahankan kredensial database saat menggunakan kembali penyimpanan PostgreSQL yang sama. Bootstrap meminta email, nama dan kata sandi admin pertama di terminal.

Buka [CodeGuard lokal](http://localhost:5173), masuk sebagai admin, lalu buat akun **DOSEN** dan **ASISTEN**. Kontrak HTTP dapat dicoba di [Swagger UI lokal](http://localhost:8000/docs). Port host frontend dan API dapat diubah lewat `WEB_PORT` dan `API_PORT`. Job `migrate` selesai dengan exit code 0 sebelum API dan worker mulai. Untuk menghentikan stack, jalankan `docker compose down`. Data tetap tersimpan di direktori proyek.

## Alur penggunaan

1. **Dosen** membuat kelas, menugaskan asisten, dan membuat tugas. Pilih bahasa serta ambang kemiripan. Unggah satu file starter jika kode dari dosen perlu dikecualikan.
2. **Dosen atau asisten kelas** mengunggah ZIP. Gunakan nama mahasiswa/identitas sebagai nama file di root, misalnya `24001.py` dan `24002.py`. Untuk submission multifile, gunakan folder mahasiswa langsung di root seperti `24001/main.cpp`, `24001/util.h`, `24002/main.cpp`.
3. Halaman analisis mengikuti status `QUEUED → RUNNING → SUCCEEDED`. Jika sintaks gagal diproses, status `FAILED` memuat pesan untuk membantu perbaikan.
4. Atur slider, buka sel heatmap atau baris peringkat, lalu periksa dua panel kode. Setiap sorotan menunjuk ke file dan nomor baris asli. Ekspor CSV atau PDF mengikuti ambang yang dipilih.

| Aturan input | Nilai |
| --- | --- |
| Bahasa per tugas | Python `.py`, Java `.java`, C++ `.cpp`, `.cc`, `.h` |
| Ukuran batch | 2–100 mahasiswa, hingga 500 baris gabungan per mahasiswa |
| Batas ZIP | 8 MiB saat upload, 16 MiB isi terdekompresi, 2.000 entri, 256 KiB per file |
| Isi | Teks UTF-8. Entri terenkripsi, link, path traversal dan ekstensi di luar bahasa tugas ditolak. |

## Arsitektur dan penyimpanan

| Komponen | Tanggung jawab |
| --- | --- |
| React, TypeScript, Tailwind, Lucide, PrismJS | Dashboard, form unggah, heatmap dan peninjauan kode. Browser memakai satu origin untuk aplikasi dan API. |
| FastAPI dan SQLAlchemy async | JWT satu jam, hash Argon2id, pengecekan akses berdasarkan peran dan kelas, validasi ZIP, API hasil dan ekspor. |
| PostgreSQL 16 dan Alembic | Tujuh tabel domain untuk akun, kelas, penugasan, tugas, submission, run, dan pasangan. Snapshot run menyimpan input serta konfigurasi saat unggah. |
| Redis dan Celery | API menyimpan input lebih dulu. Dispatcher mengirim ID pekerjaan ke Redis dan worker menyimpan hasil lengkap secara transaksional. |
| Engine Python | Tree-sitter menormalisasi identifier dan literal. Rolling hash membentuk k-gram, Winnowing memilih fingerprint. Setelah pengurangan fingerprint template, skor dihitung dengan indeks Jaccard dan dinyatakan dalam persen. |
| Caddy pada VPS | Menyajikan aset React, meneruskan `/api/*` ke FastAPI, dan mengelola sertifikat HTTPS. |

Kode mahasiswa dibaca sebagai teks dan AST. Pembacaan ZIP berlangsung di memori dengan batas ukuran. Sumber untuk diff dan hasil persisten berada di PostgreSQL. Bind mount database, Redis, dan data sertifikat VPS ada di bawah `backend/storage/`; isinya diabaikan Git. Direktori yang mengandung kode mahasiswa perlu mendapat perlindungan yang sama dengan database.

- `backend/app/` memuat API, worker, dan engine. Revisi skema ada di `backend/alembic/versions/`.
- `frontend/src/` memuat aplikasi pengguna. `frontend/Caddyfile` mengatur penyajian di VPS.
- `scripts/` memuat inisialisasi konfigurasi, pemeriksaan skema, generator fixture dan pengukuran k6.
- Diagram, kontrak endpoint, dan hasil pengujian per fase tersedia di [arsitektur dan ERD](docs/ARCHITECTURE.md), [panduan API](docs/API.md), dan [tracker proyek](PROGRESS.md).

## Pengujian

### Unit, integrasi, dan build

Untuk pengembangan tanpa kontainer, siapkan Python 3.11+ dan Node.js 24. Contoh berikut memakai PowerShell dari root; di Linux gunakan `.venv/bin/python` dan `npm`.

```powershell
New-Item -ItemType Directory -Force .local/tmp, .local/pip-cache, .local/npm-cache | Out-Null
$env:TEMP = (Resolve-Path .local/tmp).Path
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = (Resolve-Path .local/pip-cache).Path
$env:NPM_CONFIG_CACHE = (Resolve-Path .local/npm-cache).Path
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-test.txt
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Untuk menyertakan tes integrasi, sediakan PostgreSQL dan Redis uji yang dapat dijangkau oleh pytest. Setel `CODEGUARD_INTEGRATION=1`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, dan `CODEGUARD_TEST_REDIS_URL`, lalu ulangi pytest. Role PostgreSQL uji memerlukan izin membuat database. Fixture memigrasikan database bernama unik, menjalankan worker Celery dan menghapus database ujinya setelah selesai. Untuk pengembangan UI terhadap API lokal, setel `API_ORIGIN=http://127.0.0.1:8000` sebelum `npm --prefix frontend run dev`.

### Mengukur 100 submission dengan k6

Siapkan layanan CodeGuard aktif, k6 CLI di PATH, satu akun dosen atau asisten yang berhak mengunggah, dan satu **tugas uji tanpa template**. Ambil ID numerik tugas dari URL `/tugas/{id}`. Pengujian membuat satu run baru pada tugas tersebut. [Instalasi k6](https://grafana.com/docs/k6/latest/set-up/install-k6/).

Contoh PowerShell 7 untuk Python:

```powershell
python scripts/make_load_batch.py PYTHON
$env:LOAD_BASE_URL = 'http://127.0.0.1:5173'
$env:LOAD_LANGUAGE = 'PYTHON'
$env:LOAD_ASSIGNMENT_ID = Read-Host 'ID tugas uji Python'
$env:LOAD_EMAIL = Read-Host 'Email pengunggah'
$env:LOAD_PASSWORD = Read-Host 'Kata sandi' -MaskInput
k6 run --summary-export .local/load/hasil-python.json scripts/load_test.js
Remove-Item Env:LOAD_PASSWORD
```

Untuk Bash di Ubuntu:

```bash
python3 scripts/make_load_batch.py PYTHON
read -rp 'Origin CodeGuard (mis. https://codeguard.example.org): ' LOAD_BASE_URL
read -rp 'ID tugas uji Python: ' LOAD_ASSIGNMENT_ID
read -rp 'Email pengunggah: ' LOAD_EMAIL
read -rsp 'Kata sandi: ' LOAD_PASSWORD
echo
export LOAD_BASE_URL LOAD_ASSIGNMENT_ID LOAD_EMAIL LOAD_PASSWORD
export LOAD_LANGUAGE=PYTHON
k6 run --summary-export .local/load/hasil-python.json scripts/load_test.js
unset LOAD_PASSWORD
```

Ganti bahasa generator dan `LOAD_LANGUAGE` dengan `JAVA` atau `CPP`, gunakan ID tugas dengan bahasa yang sama, dan pilih nama file ringkasan yang berbeda. Sebagai alternatif login, setel `LOAD_TOKEN` ke JWT yang masih berlaku. `LOAD_BASE_URL` adalah **origin tanpa akhiran `/api`**.

Generator membuat arsip deterministik di `.local/load/` dengan 100 identitas, masing-masing tepat 500 baris kode. Lima kelompok memakai bentuk ekspresi berbeda, sedangkan identifier dan literal bervariasi per mahasiswa. Satu virtual user mengirim satu ZIP. Timer dimulai tepat sebelum POST, mencakup antrean, komputasi, commit hasil, polling, pengambilan data serta pemeriksaan konsistensi. Login dan pembuatan fixture berada di luar timer.

Skrip mengharuskan status `SUCCEEDED`, matriks 100 × 100 simetris, serta **4.950 pasangan unik** dengan skor yang sama antara peringkat dan matriks. Threshold `max<300000` berlaku pada waktu dalam milidetik. HTTP gagal, hasil tidak lengkap, atau waktu yang melampaui batas menyebabkan k6 keluar dengan status gagal. [Threshold k6](https://grafana.com/docs/k6/latest/using-k6/thresholds/).

Pada host pengembangan, tiga pengulangan melalui Caddy untuk tiap bahasa semuanya lulus. Median end-to-end adalah **10,412 detik untuk Python, 19,447 detik untuk Java, dan 19,440 detik untuk C++**. Protokol yang diuji adalah HTTP loopback, dengan satu batch aktif pada satu waktu. Rincian host dan seluruh sampel ada di [Fase 5 pada tracker](PROGRESS.md).

## Deployment pada VPS Ubuntu

Contoh ini menggunakan satu VPS Ubuntu 24.04 LTS dengan Docker Engine dan Docker Compose **v2.24.4+**. Overlay menggunakan `!override` untuk mengganti port lokal dengan port publik Caddy. Ikuti pemasangan Docker dari repositori resmi sesuai versi Ubuntu, lalu verifikasi `docker version` dan `docker compose version`. Jalankan perintah Docker berikut sebagai operator yang memiliki akses ke daemon. [Docker Engine untuk Ubuntu](https://docs.docker.com/engine/install/ubuntu/) dan [aturan merge Compose](https://docs.docker.com/reference/compose-file/merge/).

1. Arahkan DNS A domain aplikasi ke IP publik VPS. Jika domain memakai AAAA, arahkan IPv6 ke VPS yang sama. Buka TCP 80 dan 443 pada firewall penyedia dan host, serta pertahankan akses SSH operator. Caddy menggunakan domain publik dan port tersebut untuk HTTPS otomatis. [Automatic HTTPS Caddy](https://caddyserver.com/docs/automatic-https).
2. Salin sumber proyek ke direktori milik operator, misalnya `/srv/codeguard`. Kecualikan `.env`, `.local/`, `.venv/`, `node_modules/`, dan data runtime `backend/storage/` dari workstation. Build dilakukan di VPS dari Dockerfile.
3. Di root proyek pada VPS, buat konfigurasi dengan file privat:

   ```bash
   cd /srv/codeguard
   umask 077
   python3 scripts/init_env.py
   chmod 600 .env
   nano .env
   ```

   Tambahkan `CODEGUARD_DOMAIN` dengan hostname aktual, misalnya `CODEGUARD_DOMAIN=codeguard.example.org`. Gunakan hostname tanpa skema atau path. Simpan konfigurasi ini untuk restart dan pembaruan berikutnya.
4. Gunakan kedua file Compose untuk seluruh perintah VPS. Fungsi shell berikut berlaku dalam sesi Bash saat ini:

   ```bash
   cg() { docker compose -f docker-compose.yml -f docker-compose.vps.yml "$@"; }
   cg config -q
   cg up --build -d
   cg ps -a
   cg exec api alembic current
   cg exec api python -m app.bootstrap
   ```

5. Buka domain di browser. Periksa `https://DOMAIN/api/health` dengan mengganti `DOMAIN` menjadi hostname aktual; respons sehat adalah `{"status":"ok"}`. Masuk sebagai admin, buat akun dosen, lalu unggah satu tugas uji melalui akun dosen. Periksa status sampai selesai. Hanya Caddy menerbitkan port host pada konfigurasi VPS. API, PostgreSQL, dan Redis diakses melalui jaringan internal Compose.

### Operasi setelah deployment

- **Log dan antrean.** Jalankan `cg logs --tail=100 frontend api worker migrate` dan `cg exec worker celery -A app.worker:celery inspect ping`. Run yang lama berada di antrean memerlukan API, Redis, dan worker yang aktif.
- **Cadangan.** Dari Bash dengan fungsi `cg` di atas, jalankan `mkdir -p .local/backups`, lalu `cg exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > ".local/backups/codeguard-$(date +%Y%m%d-%H%M%S).dump"`. Cadangan ini memuat kode sumber mahasiswa. Simpan salinan terproteksi di lokasi pemulihan bersama konfigurasi dan data sertifikat yang diperlukan. Uji pemulihan dump dengan `pg_restore` ke database kosong yang terpisah.
- **Pembaruan.** Cadangkan data, perbarui sumber proyek, jalankan `cg config -q` dan `cg up --build -d`. Periksa job migrasi, health endpoint, login dan satu analisis. `cg down` menghentikan layanan; bind mount mempertahankan data.
- **Hasil pengujian.** Pengukuran sintetis menguji jalur teknis pada host yang tercatat. Ulangi k6 pada VPS tujuan untuk mengetahui waktu pada CPU, memori, disk dan jaringan deployment. Pengukuran precision/recall untuk penerimaan akademik tetap memerlukan dataset tugas nyata berlabel.
