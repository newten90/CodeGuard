# API CodeGuard

Jalankan perintah berikut dari root proyek dengan Docker Engine aktif.

```powershell
python scripts/init_env.py
docker compose up --build -d
docker compose exec api python -m app.bootstrap
```

Perintah terakhir meminta email, nama dan kata sandi admin pertama melalui terminal. Jika admin aktif sudah tersedia, gunakan akun tersebut. Buka [Swagger UI](http://localhost:8000/docs) untuk mencoba API atau [OpenAPI JSON](http://localhost:8000/openapi.json) untuk kontrak parameter. Alamat frontend menggunakan proxy `/api` pada origin yang sama.

## Sesi dan peran

Kirim `POST /api/auth/login` dengan JSON berisi `email` dan `password`. Ambil `access_token` dari respons, lalu kirim header `Authorization: Bearer <access_token>` pada permintaan berikutnya. Token HS256 berlaku satu jam. Perubahan akun melalui admin membatalkan token sebelumnya. Password disimpan dengan Argon2id.

| Akses | Operasi |
| --- | --- |
| Semua akun aktif | `GET /api/auth/me` |
| ADMIN | `GET, POST /api/users`, `PUT /api/users/{user_id}`, `GET /api/admin/status`. Untuk menonaktifkan akun, gunakan `active: false`. Status sistem menampilkan jumlah akun aktif dan jumlah run per status. |
| DOSEN | `GET /api/assistants` untuk mencari asisten aktif, `POST /api/classes` untuk membuat kelas, `PUT, DELETE /api/classes/{class_id}` untuk mengubah atau menghapus kelas milik sendiri. |
| DOSEN | `PUT, DELETE /api/classes/{class_id}/assistants/{assistant_id}` untuk penugasan dan pencabutan. `POST /api/classes/{class_id}/assignments` serta `PUT, DELETE /api/assignments/{assignment_id}` untuk pengelolaan tugas. |
| DOSEN dan ASISTEN kelas tersebut | `GET /api/classes`, `GET /api/classes/{class_id}`, `GET /api/classes/{class_id}/assistants`, `GET /api/classes/{class_id}/assignments`, `GET /api/assignments/{assignment_id}`, unggah submission dan baca hasil. |

Bentuk kelas saat dibuat adalah `{"code":"ALGO-A","name":"Algoritma A"}`. Untuk tugas gunakan `{"title":"Rekursi","language":"PYTHON","default_threshold":50}`. Bahasa lain adalah `JAVA` dan `CPP`. Operasi PUT kelas dan tugas menerima semua field yang dapat diedit. Penggantian bahasa mengosongkan template pada tugas. Run terdahulu tetap memakai snapshot konfigurasi saat upload.

## Upload dan siklus analisis

1. Jika tugas memakai starter, dosen mengirim byte file UTF-8 ke `PUT /api/assignments/{id}/template?filename=starter.py` dengan `Content-Type: application/octet-stream`. `DELETE` pada path template menghapusnya dari konfigurasi tugas.
2. Kirim byte arsip sebagai **seluruh body** ke `POST /api/assignments/{id}/runs` dengan `Content-Type: application/zip`. Di browser, objek `File` dapat langsung menjadi `fetch(..., {body: file})`. Respons HTTP 202 memuat ID run dan status awal.
3. Pantau `GET /api/runs/{id}`. Status bergerak dari `QUEUED` ke `RUNNING`, lalu `SUCCEEDED` atau `FAILED`. Pesan kegagalan tersedia di `error_message`. Untuk kesalahan sintaks, perbaiki kode dan unggah ulang. Riwayat tersedia di `GET /api/assignments/{id}/runs`.
4. Baca hasil setelah `SUCCEEDED`. Jika Redis sedang terputus, PostgreSQL menyimpan run dan input sampai dispatcher berhasil mengirimkannya kembali.

Struktur ZIP yang diterima memakai satu file per mahasiswa di root (misalnya `24001.py`, `24002.py`), atau nama folder tingkat pertama sebagai identitas mahasiswa (misalnya `24001/main.cpp`, `24001/lib/helper.h`, `24002/main.cpp`). Beberapa file milik satu mahasiswa ditempatkan dalam satu folder. Arsip dikirim tanpa folder pembungkus seluruh kelas.

| Batas | Nilai |
| --- | --- |
| Batch | 2–100 mahasiswa, maksimal 500 baris gabungan per mahasiswa |
| Transport dan ekstraksi | ZIP maksimal 8 MiB, jumlah isi terdekompresi maksimal 16 MiB, maksimal 2.000 entri, maksimal 256 KiB per file |
| Isi | Teks UTF-8, ekstensi sesuai bahasa tugas. ZIP mendukung stored dan deflate. Setiap file dibaca langsung di memori. |

## Hasil dan laporan

| Endpoint GET | Bentuk hasil |
| --- | --- |
| `/api/runs/{id}/pairs?threshold=50` | Peringkat menurun, ID pasangan dan submission, identitas kedua mahasiswa, skor, serta jumlah baris cocok unik pada tiap sisi. Parameter yang dihilangkan memakai threshold snapshot. Gunakan 0 untuk semua pasangan. |
| `/api/runs/{id}/heatmap` | `students` dan `matrix` simetris sesuai urutan mahasiswa. Diagonal bernilai `null`. |
| `/api/runs/{id}/pairs/{pair_id}` | `left.files` dan `right.files` berisi kode asli per file. `matched_intervals` memuat file, baris awal, dan baris akhir inklusif berbasis satu pada setiap sisi. |
| `/api/runs/{id}/export/csv?threshold=50` | CSV UTF-8 dengan BOM. Kolom berisi identitas, skor dan jumlah baris cocok pada setiap sisi. |
| `/api/runs/{id}/export/pdf?threshold=50` | PDF A4 dengan kelas, tugas, waktu selesai UTC, ringkasan seluruh pasangan, threshold, dan tabel pasangan yang lolos filter. |

Kode respons meliputi 401 untuk kredensial atau sesi tidak valid, 403 untuk operasi di luar peran, 404 untuk objek di luar kelas pengguna, 409 untuk konflik atau hasil yang belum tersedia, 413 untuk body terlalu besar, dan 422 untuk input yang gagal divalidasi.
