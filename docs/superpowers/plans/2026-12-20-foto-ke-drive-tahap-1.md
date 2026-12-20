# Foto ke Drive, Tahap 1: Rencana Kerja

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Dikerjakan langsung di satu sesi, atas permintaan pemilik.

**Goal:** Foto lama dan baru terunggah ke Drive dengan susunan rapi dan MD5 terbukti sama, tanpa mengubah cara aplikasi menampilkan foto.

**Architecture:** `drive.py` satu-satunya yang mengenal Google. `drive_sinkron.py` berisi aturan letak dan alur sinkron, menerima objek drive apa pun sehingga bisa diuji dengan tiruan. `perkakas/` hanya pintu baris perintah.

**Tech Stack:** Python 3.12+, google-api-python-client 2.204.1, google-auth-oauthlib 1.6.0, unittest.

**Spec:** `docs/superpowers/specs/2026-12-20-foto-ke-drive-design.md`

## Global Constraints
- Scope hanya `https://www.googleapis.com/auth/drive.file`.
- Setelan Drive kosong berarti fitur mati; aplikasi tetap jalan tanpa paket Google.
- Token, secret, nama pemohon, dan NIK tidak pernah dicetak atau dipakai sebagai nama.
- Kueri harus jalan di SQLite dan PostgreSQL. Tidak ada transaksi terbuka selama mengunggah.
- File lokal tidak pernah dihapus di tahap ini.
- Uji tidak menghubungi Google dan tidak memakai `data/`.

## Review Focus
1. Folder atau file dibuang orang lewat web Drive: folder dibuat ulang, foto tidak dianggap `migrated` (Tugas 3).
2. Jaringan putus di tengah putaran: berhenti, foto yang tersisa tidak ditandai `gagal` (Tugas 3).
3. Nomor berkas memuat `/`, kosong, atau kembar: folder tetap satu tingkat dan file tidak bertabrakan (Tugas 2).
4. Foto rusak permanen tidak menyumbat antrean saat `--batch-size` kecil (Tugas 3).
5. Foto dihapus petugas saat sedang diunggah: file Drive ikut dibuang (Tugas 3).

### Tugas 1: Kolom, tabel, dan antrean buang
**Files:** ubah `berkas/db.py`, `berkas/dokumen/foto.py`, `berkas/foto_hp.py`; uji `uji/uji_drive.py`.
**Produces:** kolom `drive_file_id, drive_status, drive_md5, drive_letak, drive_waktu` di `foto_lapang` dan `foto_hp`; tabel `drive_folder(jalur, folder_id, dibuat)` dan `drive_buang(file_id, dicatat)`; `db.antre_buang_drive(k, file_id)`.
`drive_waktu` adalah waktu terakhir diproses; untuk `migrated` berarti waktu terverifikasi.
- [ ] Uji gagal: migrasi pada tabel tanpa kolom menambah kolom dan mempertahankan baris; diulang tetap aman.
- [ ] Uji gagal: `foto.atur`, `foto.hapus_semua`, `foto_hp.hapus` mengantre ID file; foto tanpa ID tidak diantre.
- [ ] Implementasi, uji lulus, commit.

### Tugas 2: Letak dan nama di Drive
**Files:** buat `berkas/drive_sinkron.py`.
**Produces:** `letak(tabel, r) -> (folder, nama)`, `kandidat(k) -> [dict]`.
- [ ] Uji gagal, nilai persis: `Foto/Hak Milik/2026/00123 - 45-2026` + `BAP 0048 foto 731.jpg`; tanpa NIB `Tanpa NIB - 45-2026`; tanpa nomor memakai `0048`; HP terhubung `HP 0048 2026-12-20 0915 foto 88.jpg`; HP lepas `Foto/Belum terhubung/2026/45-2026`.
- [ ] Implementasi, uji lulus, commit.

### Tugas 3: Alur sinkron
**Consumes:** Tugas 1 dan 2.
**Produces:** `jalankan(k, d, induk, batas=0, lapor=print) -> Hasil(sukses, gagal, pindah, sisa, bita)`, `rencana(k) -> Hasil`, galat `Berhenti`, `Galat`, `TidakAda`, `SudahAda` di `berkas/drive.py`. Objek `d` punya `id_baru()`, `buat_folder(id, nama, induk)`, `unggah(id, nama, induk, isi, tipe)`, `info(id)`, `pindah(id, nama, induk)`, `buang(id)`.
- [ ] Uji gagal: MD5 cocok; MD5 beda; terputus sesudah unggah lalu lanjut (satu file saja); dijalankan dua kali; file lokal hilang; batas; lima butir Review Focus; pindah folder saat NIB berubah; antrean buang; `rencana` tidak mengubah apa pun.
- [ ] Implementasi, uji lulus, commit.

### Tugas 4: Klien Google
**Files:** lengkapi `berkas/drive.py`; ubah `requirements.txt`, `.env.contoh`, `deploy/sipantas.env.contoh`.
**Produces:** `aktif() -> bool`, `sambung() -> Drive`, `terjemahkan(galat) -> Exception`.
- [ ] Uji gagal dengan `HttpMockSequence`: 404, 409, 401, 403 kuota, 403 lain; isi permintaan unggah memuat ID dan folder.
- [ ] Implementasi, uji lulus, commit.

### Tugas 5: Baris perintah dan pemasangan
**Files:** buat `berkas/perkakas/drive_masuk.py`, `berkas/perkakas/drive_sinkron.py`, `deploy/sipantas-drive.service`, `deploy/sipantas-drive.timer`; ubah `DEPLOY.md`.
- [ ] Uji gagal: `--dry-run` jalan tanpa setelan; `--batch-size` negatif ditolak; proses kedua ditolak kunci; `drive_masuk` menolak menulis ke dalam repo dan tidak mencetak token.
- [ ] Implementasi, seluruh uji, commit.
- [ ] Pemilik menjalankan login, lalu satu unggahan nyata dengan gambar buatan.

`--kembalikan` (ganti akun) dikerjakan di tahap 2, karena memakai pengunduhan yang dibuat di sana.
