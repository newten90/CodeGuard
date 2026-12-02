# Arsitektur CodeGuard

CodeGuard membantu dosen dan asisten praktikum meninjau kemiripan kode dalam satu tugas. Unit perbandingan adalah dua mahasiswa dalam batch yang sama. Skor dan sorotan baris membantu peninjau memeriksa konteks sebelum mengambil keputusan.

## Acuan dan batas desain

Project charter, halaman 2–3 pada PDF di root, menetapkan satu VPS, alat sumber terbuka, akses lewat HTTPS, dan batas akses per kelas. Bahasa tugas adalah Python (`.py`), Java (`.java`), atau C++ (`.cpp`, `.cc`, `.h`). Cakupan analisis hanya kode yang diunggah ke tugas. LMS, SSO, penelusuran internet/GitHub, analisis teks non-kode, dan klien mobile berada di luar cakupan.

| Sasaran penerimaan | Cara mengukur pada fase terkait |
| --- | --- |
| 100 submission × hingga 500 baris dalam ≤5 menit | Ukur sejak unggah sampai hasil lengkap tersimpan, termasuk antrean dan 4.950 pasangan. |
| Precision ≥85% dan recall ≥75% | Evaluasi pasangan pada dataset berlabel dengan threshold yang dicatat. |
| Pemeriksaan ≥50% lebih cepat | Bandingkan waktu peninjauan manual dan berbantuan pada tugas uji dengan ≥50 submission. |
| SUS ≥70 dan ketersediaan ≥95% selama UAT | Kuesioner pengguna dan pengamatan layanan selama UAT. |

Fase 1 menyediakan fondasi layanan dan skema. Fase 2 menyediakan engine. Pada Fase 3, API menyimpan input, Celery menjalankan engine melalui Redis, dan PostgreSQL menyimpan hasil. Frontend Fase 4 menghubungkan ketiga peran ke alur pengelolaan kelas dan peninjauan hasil.

## Komponen dan aliran data

```mermaid
flowchart LR
    U[Browser] --> WEB[React / Vite]
    WEB -->|/api| API[FastAPI]
    API -->|SQLAlchemy async| PG[(PostgreSQL)]
    API -->|run_id| Q[(Redis)]
    Q --> W[Celery worker]
    W -->|input dan hasil| PG
    W --> E[tree-sitter dan Winnowing]
    E --> W
    M[Alembic] --> PG
```

| Komponen | Tanggung jawab |
| --- | --- |
| Frontend | React, TypeScript, Tailwind dan Lucide menampilkan ruang kerja sesuai peran. Browser mengakses API melalui proxy satu origin. React Query mengelola data dan polling batch aktif. PrismJS menampilkan kode per file dan per baris di halaman perbandingan. |
| API | Endpoint `GET /api/health` mengecek keterjangkauan database dan keberadaan tabel run. FastAPI memvalidasi JWT, peran aktif, keanggotaan kelas, dan ZIP sebelum menerima run. |
| Redis dan Celery | Broker internal dan proses worker terpisah dari HTTP. Pesan analisis membawa ID run. PostgreSQL menyimpan status dan hasil. |
| PostgreSQL 16 | Menyimpan pengguna, kepemilikan kelas, template, isi submission, konfigurasi per run, serta pasangan dan interval. |
| Alembic | Servis sekali jalan setelah database siap. API dan worker menunggu migrasi sukses. |

Pada Compose lokal, frontend dan API terikat ke loopback. PostgreSQL dan Redis hanya di jaringan internal Compose. Data persisten berada di `backend/storage/postgres/` dan `backend/storage/redis/`. Dengan override VPS, Caddy melayani build React dari `/srv`, menangani HTTPS, dan meneruskan `/api/*` ke FastAPI di jaringan internal. Panduan deployment tersedia di [README](../README.md).

## ERD

```mermaid
erDiagram
    USERS ||--o{ CLASSES : mengampu
    USERS ||--o{ CLASS_ASSISTANTS : bertugas
    CLASSES ||--o{ CLASS_ASSISTANTS : menugaskan
    CLASSES ||--o{ ASSIGNMENTS : memiliki
    USERS ||--o{ SIMILARITY_RUNS : meminta
    ASSIGNMENTS ||--o{ SIMILARITY_RUNS : dianalisis
    SIMILARITY_RUNS ||--o{ SUBMISSIONS : mencakup
    SUBMISSIONS ||--o{ SIMILARITY_PAIRS : sisi_kiri
    SUBMISSIONS ||--o{ SIMILARITY_PAIRS : sisi_kanan
    USERS {
        bigint id PK
        string email
        string role
        text password_hash
    }
    CLASSES {
        bigint id PK
        bigint lecturer_id FK
        string lecturer_role FK
        string code
    }
    CLASS_ASSISTANTS {
        bigint class_id PK,FK
        bigint assistant_id PK,FK
        string assistant_role FK
    }
    ASSIGNMENTS {
        bigint id PK
        bigint class_id FK
        string language
        decimal default_threshold
        text template_source
    }
    SIMILARITY_RUNS {
        bigint id PK
        bigint assignment_id FK
        bigint requested_by FK
        string status
        decimal threshold
        int k_gram
        int window_size
    }
    SUBMISSIONS {
        bigint id PK
        bigint run_id FK
        string student_key
        jsonb files
    }
    SIMILARITY_PAIRS {
        bigint id PK
        bigint run_id FK
        bigint left_id FK
        bigint right_id FK
        decimal score
        jsonb matched_intervals
    }
```

## Integritas, akses, dan siklus hidup

- Email pengguna unik tanpa membedakan huruf besar/kecil. Kolom `password_hash` disediakan untuk hash Argon2/bcrypt dari layanan autentikasi. Akun dapat dinonaktifkan untuk mempertahankan riwayat.
- Foreign key gabungan pengguna dan peran memastikan bahwa pengampu kelas adalah DOSEN dan anggota `class_assistants` adalah ASISTEN. Satu asisten dapat ditugaskan ke beberapa kelas.
- API mengotorisasi setiap operasi terhadap kelas asal objek lewat relasi di ERD. ADMIN mengelola akun dan melihat statistik sistem. DOSEN mengelola kelas miliknya beserta tugas, template, penugasan asisten dan analisis. ASISTEN dapat mengunggah batch dan membaca hasil di kelas tempat ia terdaftar. Pencabutan penugasan diperiksa pada permintaan berikutnya.
- Satu ZIP yang diterima membentuk satu run. Bahasa, template, threshold, k, dan ukuran window disalin saat run dibuat sehingga perubahan tugas berlaku bagi run selanjutnya. Setiap submission menyimpan identitas mahasiswa yang unik per run dan peta JSONB dari path relatif ke teks asli. Bentuk ini mendukung beberapa file untuk satu mahasiswa; tokenisasi dilakukan per file.
- Kedua FK gabungan `(run_id, left_id)` dan `(run_id, right_id)` harus merujuk ke submission dari run tersebut. Urutan `left_id < right_id` dan kunci unik mencegah perbandingan dengan diri sendiri, pasangan terbalik, dan duplikasi. Menghapus kelas menghapus tugas dan hasil turunannya.
- Skor dan threshold memakai `NUMERIC(5,2)` dari 0 sampai 100. Indeks `(run_id, score)` mendukung peringkat dan filter. Semua skor disimpan agar perubahan slider tidak memerlukan analisis ulang. Setiap elemen `matched_intervals` menyimpan lokasi kiri dan kanan beserta nama file, baris awal, dan baris akhir inklusif berbasis satu. Hitungan baris laporan menggunakan gabungan interval per file pada tiap sisi.

## Kontrak pemrosesan Fase 2–3

1. API membaca ZIP dengan batas byte saat streaming, lalu memeriksa entri, path, jenis, ekstensi, ukuran dan isi UTF-8. Dekompresi berlangsung di memori per entri. Buffer arsip ditutup setelah validasi, termasuk pada kegagalan. Tidak ada file hasil ekstraksi di disk.
2. API menyimpan run berstatus `QUEUED` dan snapshot submission dalam satu transaksi. Dispatcher mengambil run yang telah di-commit memakai `FOR UPDATE SKIP LOCKED`, menerbitkan ID ke Redis dan mencatat waktu pengiriman. Polling per dua detik menangani broker yang kembali tersedia. Pesan yang terkirim dua kali aman karena worker memegang advisory lock PostgreSQL per run dan memeriksa status terminal. Run yang tertinggal di status `RUNNING` dapat dikirim ulang setelah sepuluh menit.
3. Worker membaca kode sebagai teks, mem-parse AST tree-sitter, menormalisasi identifier/literal dan menyimpan posisi token. Kode mahasiswa tidak dieksekusi. Rolling hash membentuk k-gram; Winnowing memilih minimum paling kanan per window. Kurangi himpunan fingerprint template dari setiap submission sebelum menghitung skor.
4. Worker menyimpan skor simetris dan rentang baris asal, menandai run `SUCCEEDED` bersama hasil lengkap dalam satu transaksi. Kegagalan dicatat sebagai `FAILED` dengan waktu selesai dan pesan yang aman. Tampilan menggunakan hasil dari run yang selesai.
5. API menyediakan daftar pasangan, heatmap, diff, serta ekspor CSV/PDF sesuai akses kelas. Target kinerja dan akurasi pada charter dinilai setelah engine dan API tersedia.

## Lokasi implementasi

Worker dapat mengimpor `analyze_batch` dari `app.engine`. Masukannya adalah nilai bahasa tugas (`PYTHON`, `JAVA`, `CPP`), peta dari ID submission ke peta path dan teks, serta opsi `template_source`, `k` dan `w`. Iterator menghasilkan `PairResult` untuk setiap pasangan ID, berurutan dari ID kecil ke besar. Satu pemanggilan mewakili satu run. Template dan setiap file diproses sekali sebelum membandingkan pasangan.

| Keputusan engine | Perilaku |
| --- | --- |
| Token dan lokasi | Token menyimpan baris awal/akhir berbasis satu dan kolom byte UTF-8 berbasis nol dengan ujung eksklusif. Batas blok Python mempertahankan efek indentasi. Kesalahan sintaks yang dilaporkan grammar menghasilkan `SourceSyntaxError` dengan nama file dan lokasi. |
| Fingerprint | Hash polinomial 64-bit bergeser satu token per langkah. Winnowing memilih minimum paling kanan dan menyimpan setiap posisi terpilih sekali. Default `k=5`, `w=4`. Jika jumlah hash kurang dari `w`, semua hash membentuk satu window. File dengan token kurang dari `k` tidak menghasilkan fingerprint. |
| Skor | Setelah menghapus hash template, skor Jaccard = 100 × jumlah hash unik bersama / jumlah hash unik gabungan. Jika gabungan kosong, skor 0,00%. Hasil memakai `Decimal` dua tempat desimal. Filter threshold dapat diterapkan sesudahnya. |
| Sorotan | Rentang baris inklusif disimpan untuk kedua file. Untuk hash berulang, lokasi dipasangkan sesuai urutan file dan baris. Jika satu sisi memiliki lebih banyak kemunculan, lokasi terakhir pada sisi lain dapat ditampilkan kembali. Rentang beririsan atau bersebelahan digabung jika lokasinya bersambung pada kedua sisi. `dataclasses.asdict(match)` menghasilkan objek JSON untuk setiap interval. |

Referensi implementasi tersedia pada [binding Python tree-sitter](https://github.com/tree-sitter/py-tree-sitter) dan [makalah Winnowing](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf).

Model tersedia di `backend/app/models.py` dan revisi awal yang berdiri sendiri di `backend/alembic/versions/0001_initial_schema.py`. Jalankan verifikasi dari root sesuai `PROGRESS.md`.
