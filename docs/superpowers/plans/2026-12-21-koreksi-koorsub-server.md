# Koreksi Koorsub — sisi server — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Petugas menandai berkas Siap koreksi (server membekukan PDF BAP/Risalah/SK), Koorsub mengambil dan menjawabnya lewat API HP, dan petugas melihat hasil + PDF koreksi di web.

**Architecture:** Modul baru `berkas/koreksi.py` memegang semua logika (putaran, daftar, jawab, riwayat) di atas tabel baru `koreksi` dan folder `koreksi/`. Rute web di `berkas/rute/berkas.py` + kartu di `_panel_terbit` (`web.py`); rute HP di `berkas/rute/hp.py`. Perakitan memakai `terbitkan.rakit()` (diberi parameter `tujuan`) dan `pdf.ke_pdf()`.

**Tech Stack:** Flask, SQLite/PostgreSQL tanpa ORM, unittest.

**Spec:** `D:\DEV\sipantas-mobile\docs\superpowers\specs\2026-12-21-koreksi-koorsub-design.md`

## Global Constraints

- Peran baru `koorsub`, nama tampil "Koorsub". Di web diperlakukan seperti petugas.
- Status koreksi: `menunggu`, `setuju`, `perbaikan`, `batal`. Label web: Menunggu / Disetujui / Perlu perbaikan / Dibatalkan.
- Dokumen satu putaran: `bap`, `risalah`, dan `sk` hanya bila `risalah.kesimpulan` (bawaan `dikabulkan`) = `dikabulkan`.
- Perakitan tanpa nomor dan tanpa baris `dokumen_terbit`; tidak menulis ke `keluaran/`.
- File di `jalur.KOREKSI` (= `<AKAR>/koreksi`), tidak pernah ke Google Drive.
- `komentar` paling panjang 2000 karakter; PDF koreksi paling besar 50 MB dan harus diawali `%PDF`.
- Kode galat API: `token_tidak_berlaku` 401, `bukan_koorsub` 403, `tidak_ada` 404, `permintaan_salah` 400, `pdf_rusak` 400, `terlalu_besar` 413, `sudah_diperiksa` 409, `dibatalkan` 409.
- Uji: `python -m unittest discover -s uji -t . -p "uji_*.py"`; kegagalan `uji_dokumen`/`uji_konteks` diabaikan.

## Review Focus

1. Petugas menekan Siap koreksi dua kali → putaran lama yang masih menunggu jadi `batal`, HP yang lalu mengirim jawaban untuknya mendapat 409 `dibatalkan` (uji Task 3).
2. WorkManager mengirim ulang jawaban yang sama → 200, file koreksi tidak berganda (uji Task 3).
3. Satu dokumen gagal dirakit (mis. template tidak ada) → tidak ada baris koreksi baru dan tidak ada putaran lama yang dibatalkan (uji Task 1).
4. Petugas lain (bukan pemilik) membuka PDF koreksi berkas orang lain → 403 (uji Task 2).
5. Petugas biasa memanggil API koreksi HP → 403 `bukan_koorsub` (uji Task 3).

---

### Task 1: Peran, tabel, dan modul `koreksi`

**Files:**
- Modify: `berkas/izin.py` (`KOORSUB = "koorsub"`, masuk `NAMA_PERAN`, `PILIHAN_PERAN`; fungsi `koorsub(pengguna)` → peran koorsub atau admin)
- Modify: `berkas/jalur.py` (`KOREKSI`)
- Modify: `berkas/db.py` (tabel `koreksi` di SKEMA + indeks `(status)` dan `(berkas_id)`)
- Modify: `berkas/dokumen/terbitkan.py` (`rakit(k, berkas_id, jenis, tujuan=None)`; `None` = perilaku lama)
- Create: `berkas/koreksi.py`
- Test: `uji/uji_koreksi.py` (Dasar = `uji_web.Dasar`, `koreksi.DIR_KOREKSI` ke folder sementara)

**Interfaces (Produces):**
- Tabel `koreksi(id, berkas_id FK CASCADE, putaran INT, jenis TEXT, file_pdf TEXT, status TEXT DEFAULT 'menunggu', komentar TEXT, file_koreksi TEXT, dibuat_oleh, dibuat_pada DEFAULT now, diperiksa_oleh, diperiksa_pada)`
- `koreksi.DIR_KOREKSI`
- `koreksi.buat_putaran(k, berkas_id, pengguna_id) -> list[dict]` — baris baru; `ValueError` berpesan bila satu dokumen gagal (tidak ada yang tertulis). Set `berkas.status='diperiksa'`. Commit di sini.
- `koreksi.jenis_putaran(k, berkas_id) -> list[str]`
- `koreksi.menunggu(k) -> list[dict]` (id, berkas_id, nomor_berkas, nama_pemohon, jenis, putaran, dibuat_pada), urut lama→baru.
- `koreksi.muat(k, kid) -> dict | None`
- `koreksi.jawab(k, kid, pengguna_id, hasil, komentar, isi_pdf) -> dict` — `ValueError("sudah_diperiksa"|"dibatalkan"|"permintaan_salah"|"pdf_rusak")`; jawaban sama berulang = kembalikan baris tanpa menulis ulang file.
- `koreksi.riwayat(k, berkas_id) -> list[dict]` (+ nama pemeriksa), terbaru dulu.
- `koreksi.jalur(nama_file) -> str`
- Pembuat PDF dipisah: `koreksi._ke_pdf(jalur_docx) -> bytes` (memanggil `pdf.ke_pdf`), supaya uji bisa menggantinya.

- [ ] **Step 1: Failing tests** (`uji/uji_koreksi.py`, `mock.patch.object(koreksi, "_ke_pdf", return_value=b"%PDF-1.4 uji")` dan `mock.patch.object(terbitkan, "rakit", ...)` yang menulis docx kosong ke `tujuan`):
  - `test_putaran_dikabulkan_tiga_dokumen`: jenis `["bap","risalah","sk"]`, putaran 1, status menunggu, file ada di DIR_KOREKSI, `berkas.status == "diperiksa"`, `dokumen_terbit` tidak bertambah.
  - `test_putaran_ditolak_tanpa_sk`: kesimpulan `ditolak` → `["bap","risalah"]`.
  - `test_putaran_kedua_membatalkan_yang_menunggu`: putaran 2; semua baris putaran 1 `batal`.
  - `test_gagal_rakit_tidak_menulis_apa_pun`: rakit melempar untuk `risalah` → `ValueError`, jumlah baris koreksi tetap, putaran lama tetap `menunggu`, folder tidak bertambah.
  - `test_menunggu_hanya_status_menunggu`, `test_jawab_setuju`, `test_jawab_perbaikan_wajib_pdf`, `test_jawab_ulang_sama_aman`, `test_jawab_beda_ditolak` (`sudah_diperiksa`), `test_jawab_yang_batal_ditolak` (`dibatalkan`), `test_komentar_terlalu_panjang` (`permintaan_salah`), `test_pdf_bukan_pdf` (`pdf_rusak`).
  - `test_peran_koorsub_dikenal`: `"koorsub" in izin.NAMA_PERAN`, `izin.koorsub({"peran":"koorsub"})`, bukan untuk petugas.
- [ ] **Step 2:** `python -m unittest uji.uji_koreksi -v` → FAIL/ERROR (modul belum ada).
- [ ] **Step 3: Implement** sesuai Interfaces. Nama file: `<berkas_id>-<putaran>-<jenis>.pdf` dan `<id>-koreksi.pdf`; tulis lewat file sementara + `os.replace`. Rakit ke `tempfile.TemporaryDirectory`.
- [ ] **Step 4:** `python -m unittest uji.uji_koreksi uji.uji_web -v` → PASS.
- [ ] **Step 5: Commit** "Koreksi Koorsub: peran, tabel, dan modul koreksi".

### Task 2: Web — tombol Siap koreksi, kartu riwayat, unduh PDF

**Files:**
- Modify: `berkas/rute/berkas.py` (`POST /berkas/<bid>/siap-koreksi`, `izin.pastikan_ubah`; sukses → redirect `/berkas/<bid>?pesan=koreksi_dikirim#p-terbit`, galat → halaman berkas dengan pesan)
- Modify: `berkas/rute/unduhan.py` (`GET /koreksi/<int:kid>/<jenis>` dengan jenis `asli`|`koreksi`, `izin.pastikan_lihat(berkas_id)`, inline PDF, `Cache-Control: private, no-store`)
- Modify: `berkas/web.py` (`_kartu_koreksi(riwayat, boleh_ubah)` di dalam `_panel_terbit`; form terpisah `form-koreksi` di luar `form-berkas`, seperti `form-cetak`; pesan `koreksi_dikirim`)
- Test: `uji/uji_koreksi.py`

- [ ] **Step 1: Failing tests:** `test_tombol_siap_koreksi_membuat_putaran` (POST → 303, baris ada), `test_petugas_lain_ditolak` (403 POST dan 403 GET PDF), `test_kartu_menampilkan_riwayat` (halaman berkas memuat "Koreksi Koorsub", "Menunggu", tautan `/koreksi/<id>/asli`; setelah jawab perbaikan memuat "Perlu perbaikan", komentar, dan `/koreksi/<id>/koreksi`), `test_unduh_pdf` (200, `application/pdf`), `test_baca_saja_tanpa_tombol` (berkas yatim dilihat petugas: tidak ada `form="form-koreksi"`).
- [ ] **Step 2:** jalankan → FAIL.
- [ ] **Step 3: Implement.** Tombol bernama **Siap koreksi**, dengan petunjuk singkat bahwa dokumen akan dibuat tanpa nomor untuk diperiksa Koorsub di HP.
- [ ] **Step 4:** `python -m unittest uji.uji_koreksi uji.uji_web -v` → PASS.
- [ ] **Step 5: Commit** "Koreksi Koorsub: tombol Siap koreksi dan kartu riwayat di web".

### Task 3: API HP

**Files:**
- Modify: `berkas/rute/hp.py` (`GET /api/hp/koreksi`, `GET /api/hp/koreksi/<int:kid>/pdf`, `POST /api/hp/koreksi/<int:kid>`; helper `_koorsub()` → pengguna atau jawaban galat)
- Test: `uji/uji_koreksi.py` (klien polos seperti `uji_hp.Hp`)

- [ ] **Step 1: Failing tests:** `test_api_daftar_untuk_koorsub` (JSON `koreksi` berisi id, nomor_berkas, nama_pemohon, jenis, putaran), `test_api_petugas_403` (`bukan_koorsub`), `test_api_tanpa_token_401`, `test_api_unduh_pdf` (bytes sama dengan file), `test_api_jawab_perbaikan` (multipart `hasil`,`komentar`,`koreksi` → 200, kartu web menampilkannya), `test_api_jawab_ulang_200`, `test_api_jawab_batal_409` (`dibatalkan`), `test_api_terlalu_besar_413`.
- [ ] **Step 2:** jalankan → FAIL.
- [ ] **Step 3: Implement**, `request.max_content_length = 50 MB` di rute POST (pola `kirim_foto`).
- [ ] **Step 4:** `python -m unittest uji.uji_koreksi uji.uji_hp -v` → PASS.
- [ ] **Step 5: Commit** "Koreksi Koorsub: API HP".

### Task 4: Penutup
- [ ] Jalankan seluruh uji (perintah di Global Constraints) → tidak ada kegagalan baru di luar `uji_dokumen`/`uji_konteks`.
- [ ] Cek nyata di server lokal (DB sementara): Siap koreksi pada berkas contoh menghasilkan PDF yang bisa dibuka (memakai Word di laptop ini); bila tidak ada mesin PDF, pesan galatnya jelas.
- [ ] DEPLOY.md: catatan bahwa server butuh LibreOffice untuk Siap koreksi, dan folder `koreksi/` ikut dicadangkan.
