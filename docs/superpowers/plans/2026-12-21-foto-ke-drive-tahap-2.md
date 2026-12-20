# Foto ke Drive, Tahap 2: Membaca Foto dari Drive

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Web, galeri, dan BAP tetap menampilkan foto lapangan walau file lokalnya sudah tidak ada, dengan mengambilnya dari Drive. Ini syarat sebelum tahap 4 boleh menghapus file lokal.

**Architecture:** Satu modul baru, `berkas/drive_foto.py`, menjadi satu-satunya pintu membaca isi foto: file lokal bila ada, selain itu dari Drive dengan MD5 dicocokkan. Semua pembaca (`/foto/<id>`, `/foto-hp/<id>/gambar`, gambar kecil, `foto_hp.pakai`, perakitan BAP) memanggil modul itu. Selama file lokal masih ada, perilaku aplikasi tidak berubah sama sekali.

**Tech Stack:** Python 3.12+, Flask, waitress (8 utas), google-api-python-client 2.204.1, Pillow, unittest.

**Spec:** `docs/superpowers/specs/2026-12-20-foto-ke-drive-design.md`, bagian "Membaca foto".

## Global Constraints
- Hanya foto lapangan (`foto_lapang`, `foto_hp`) yang dibaca dari Drive. Tidak ada data lain yang dikirim ke Drive.
- Pemeriksaan izin tetap dilakukan sebelum foto diambil dari Drive.
- Isi dari Drive hanya dipakai bila MD5-nya sama dengan `drive_md5`.
- BAP tidak boleh diam-diam kehilangan foto: bila satu foto gagal diambil, perakitan berhenti dengan pesan.
- Gangguan Google tidak boleh membuat halaman web macet: batas waktu pendek, tanpa ulangan, dan jeda 60 detik sesudah gagal.
- Setelan Drive kosong: aplikasi bekerja seperti sekarang.
- Uji tidak menghubungi Google dan tidak memakai `data/`. Kegagalan `uji_dokumen` dan `uji_konteks` dilewatkan (acuan usang).

## Penyimpangan dari spec
- **Gambar kecil** dibuat sendiri dengan Pillow dari foto asli yang diunduh, lewat `foto_hp.gambar_kecil` yang sudah ada, dan disimpan di `foto/hp/kecil/` seperti sekarang. `thumbnailLink` tidak dipakai, karena alamatnya kedaluwarsa dan perlu jalur kode kedua.
- **`drive_sinkron --kembalikan`** pindah ke tahap 4, bersama skrip hapus. Perintah itu baru berguna setelah file lokal dihapus.

## Review Focus
1. Google mati saat petugas membuka halaman berkas: halaman tetap terbuka cepat, foto tampil sebagai gambar pengganti, dan utas waitress tidak tertahan (Task 2 dan 3).
2. Isi unduhan berbeda dengan `drive_md5`: ditolak, tidak ditampilkan, dan tidak masuk BAP (Task 2).
3. Petugas tanpa izin meminta `/foto/<id>` milik berkas lain: 403 sebelum Drive dihubungi (Task 3).
4. Foto yang hilang di disk dan belum `migrated`: tetap dianggap tidak ada, seperti sekarang (Task 2).
5. Beberapa utas mengambil foto bersamaan: objek Drive tidak dipakai bersama antar-utas (Task 2).

---

### Task 1: `Drive.unduh` dan sambungan untuk pembaca
**Files:** ubah `berkas/drive.py`; uji `uji/uji_drive.py` (kelas `KlienGoogle`).
**Produces:**
- `Drive.unduh(fid) -> bytes` lewat `files().get_media`.
- `drive.sambung(batas_waktu=BATAS_WAKTU, ulang=ULANG)`. Nilainya diteruskan ke `httplib2.Http(timeout=...)` dan `execute(num_retries=...)`. Pemanggil yang ada tidak berubah.

- [ ] Uji gagal `test_unduh_mengembalikan_isi`: `HttpMockSequence` menjawab `b"isi foto"`, hasilnya `b"isi foto"`, dan alamatnya memuat `alt=media`.
- [ ] Uji gagal `test_unduh_404_tidak_ada`: 404 menjadi `drive.TidakAda`.
- [ ] Implementasi. Jalankan `python -m unittest uji.uji_drive` sampai lulus, lalu commit.

### Task 2: `berkas/drive_foto.py`
**Files:** buat `berkas/drive_foto.py`; ubah `berkas/dokumen/foto.py` (`ada`); uji `uji/uji_drive.py` (kelas baru `BacaFoto`, dan `DriveTiruan.unduh`).
**Consumes:** `Drive.unduh`, `drive.sambung(batas_waktu, ulang)`, `drive.aktif()`.
**Produces:**
- `class TidakTersedia(Exception)`: foto tidak bisa diambil. Pesannya untuk petugas, tanpa ID file atau token.
- `ada(tabel, r) -> bool`: file lokal ada, atau `drive_status == "migrated"` dan `drive_file_id` terisi.
- `isi(tabel, r) -> bytes`: file lokal bila ada, selain itu dari Drive. Melempar `TidakTersedia` bila tidak ada di mana pun, belum `migrated`, setelan Drive kosong, Google gagal, atau MD5 beda.
- `tabel` adalah `"foto_lapang"` atau `"foto_hp"`; `r` adalah baris yang memuat `nama_file`, `drive_file_id`, `drive_status`, `drive_md5`.
- `foto.ada(f)` memakai aturan `ada` yang sama tanpa mengimpor `drive_foto`, supaya tidak terjadi impor melingkar.

Aturan sambungan:
- Satu objek Drive per utas (`threading.local`), dibuat dengan `batas_waktu=15` dan `ulang=0`.
- Sesudah `drive.Berhenti`, permintaan berikutnya selama 60 detik langsung mendapat `TidakTersedia` tanpa menghubungi Google. Pakai variabel modul `_rehat_sampai` dan `time.monotonic()`.
- Untuk uji, `drive_foto._drive()` bisa diganti lewat `mock.patch.object`.

- [ ] Uji gagal: `test_lokal_didahulukan` (Drive tidak dipanggil), `test_lokal_hilang_diambil_dari_drive`, `test_belum_migrated_tidak_ada` (`ada` bernilai False dan `isi` melempar), `test_md5_beda_ditolak`, `test_hilang_dari_drive_tidak_tersedia`, `test_google_mati_rehat_60_detik` (panggilan kedua tidak menyentuh Drive; dengan `time.monotonic` dipajukan 61 detik, Drive dipanggil lagi), `test_setelan_kosong_tidak_tersedia`, `test_foto_ada_mengikuti_aturan_yang_sama`.
- [ ] Implementasi. Uji lulus, commit.

### Task 3: Rute web dan gambar kecil
**Files:** ubah `berkas/rute/unduhan.py` (`lihat_foto`), `berkas/rute/foto_hp.py` (`gambar`), `berkas/foto_hp.py` (`gambar_kecil`, `pakai`); uji `uji/uji_drive.py` (kelas baru `WebDrive`, turunan `DasarDrive`, memakai klien web dari `uji_web.Dasar`).
**Consumes:** `drive_foto.isi`, `drive_foto.TidakTersedia`.
**Produces:**
- `foto_hp.gambar_kecil(f) -> bytes`: menerima baris foto, bukan nama file. Gambar kecil yang sudah ada dipakai. Kalau belum ada, gambar dibuat dari `drive_foto.isi("foto_hp", f)` lalu disimpan. Kalau pengecilan gagal, isi aslinya yang dikembalikan.
- Bila `TidakTersedia` karena Google, kedua rute menjawab 200 dengan gambar pengganti SVG "Foto sedang tidak bisa diambil" dan `Cache-Control: no-store`. Foto yang memang tidak ada di mana pun tetap 404.
- `foto_hp.pakai` membaca lewat `drive_foto.isi`. Pesan galatnya tetap "File fotonya tidak ditemukan di server." bila foto tidak ada di mana pun, atau pesan dari `TidakTersedia`.

- [ ] Uji gagal: file lokal dihapus dan foto `migrated`. `/foto/<id>` dan `/foto-hp/<id>/gambar` menjawab isi yang sama dengan aslinya; `?kecil=1` menjawab JPEG dan membuat satu file di `hp/kecil/`. Pengguna tanpa izin mendapat 403 dan `DriveTiruan` tidak dipanggil sama sekali. Drive yang melempar `Berhenti` menghasilkan 200 dengan SVG dan `no-store`. Foto belum `migrated` dan tanpa file menghasilkan 404. `pakai` atas foto HP yang filenya hilang tetap menyalin ke `foto_lapang` dengan isi yang sama.
- [ ] Implementasi. Uji `uji_drive` dan `uji_foto_hp` lulus, commit.

### Task 4: BAP memakai foto dari Drive
**Files:** ubah `berkas/dokumen/terbitkan.py` (`rakit`); uji `uji/uji_drive.py` (kelas baru `BapDrive`).
**Consumes:** `drive_foto.isi`, `drive_foto.TidakTersedia`.
**Produces:** untuk `jenis == "bap"`, setiap foto yang `ada` ditulis ke `tempfile.TemporaryDirectory()` dengan nama aslinya. Jalur sementara itu diberikan ke `docxgen.render`, dan foldernya dibuang sesudah render. Bila satu foto `TidakTersedia`, lemparkan `ValueError("Foto lapangan ke-{n} tidak bisa diambil dari Google Drive: {pesan}. BAP belum dibuat; coba lagi sebentar lagi.")`. Rute cetak sudah menampilkan pesan `Exception` kepada petugas.

- [ ] Uji gagal: berkas dengan dua foto, file lokal salah satunya dihapus (`migrated`). Hasil `rakit(k, bid, "bap")` memuat dua gambar, dihitung dari `word/media/` di dalam DOCX. Isi gambar yang diambil dari Drive sama dengan aslinya. Bila Drive melempar `Berhenti`, hasilnya `ValueError` dengan teks "tidak bisa diambil dari Google Drive", dan tidak ada file baru di `DIR_KELUARAN`.
- [ ] Implementasi. Uji lulus, commit.

### Task 5: Petunjuk dan uji nyata di server
**Files:** ubah `DEPLOY.md` (bagian 13).
- [ ] Tambahkan cara uji nyata yang dijalankan pemilik di server. Pilih satu foto yang sudah `migrated`, lalu pindahkan filenya sementara (`mv` ke `/tmp`, jangan dihapus). Buka berkasnya di web dan cetak BAP. Foto harus tampil dan ikut tercetak. Setelah itu kembalikan filenya dengan `mv`.
- [ ] Jalankan semua uji. Hanya kegagalan `uji_dokumen` dan `uji_konteks` yang boleh tersisa. Commit, gabungkan ke `main`, push, lalu catat #22 di `RIWAYAT_FITUR.md` repo mobile.

## Syarat sebelum tahap 4 (dari tinjauan akhir, 2026-12-21)
Tahap 4 (hapus file lokal) baru boleh dijalankan setelah ini dikerjakan:
1. **Gambar kecil untuk foto BAP.** Halaman berkas sekarang memakai foto ukuran penuh sebagai pratinjau (`/foto/<id>`). Setelah file lokal dihapus, setiap kunjungan pertama mengunduh semua foto penuh dari Drive. Buat salinan kecil untuk `foto_lapang` seperti `foto_hp` (`?kecil=1`), dan ikut hapus saat fotonya dihapus.
2. **Catat di log** setiap `Berhenti`, `Galat`, dan terutama MD5 beda di `drive_foto.isi`: tabel dan id baris saja, tanpa ID file atau token.
3. **Bangun ulang objek Drive per utas sesudah `Berhenti`**, supaya setelan baru dari `drive_masuk` terpakai tanpa restart.
4. **Pesan petugas:** "coba lagi sebentar lagi" hanya untuk gangguan sementara (`ex.sementara`), dan `unduhan._pastikan_ada` jangan menjawab "berkas tidak ditemukan" saat Google terganggu.
5. Sisa kecil: uji `threading.local` tanpa tiruan `_drive`, uji isi salinan `pakai` sama persis, dan uji nyata galeri foto HP di DEPLOY.md.
