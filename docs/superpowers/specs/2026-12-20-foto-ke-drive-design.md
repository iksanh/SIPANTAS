# Foto ke Google Drive: rancangan

Tanggal: 2026-12-20. Status: menunggu persetujuan pemilik.

## Tujuan
- Foto yang sudah terverifikasi di Google Drive tidak perlu lagi disimpan di disk
  server (EBS). Server menyimpan metadata dan `drive_file_id`.
- Isi Drive tersusun rapi dan bisa dibaca orang tanpa aplikasi.
- Cadangan harian basis data juga ada di Drive, 30 hari terakhir.

Akun tujuan: akun Google pemilik. Akunnya harus bisa diganti nanti.

## Bukan tujuan
- `data/unggahan/` (PDF/scan pemohon) dan `keluaran/` tidak dipindahkan.
- Aplikasi HP tidak berubah: HP tetap mengirim ke server.
- File di Drive tidak pernah dibagikan lewat tautan umum.

## Yang tidak boleh terjadi
- File lokal terhapus sebelum salinannya di Drive terbukti sama.
- Kiriman petugas gagal karena Google sedang bermasalah.
- Token atau isi kredensial tercetak di log, git, atau layar.

## Pilihan yang dipertimbangkan
1. **Disk dulu, lalu timer mengunggah (dipilih).** Petugas tidak menunggu Google;
   foto lama dan baru memakai jalur yang sama. Disk tetap dipakai sementara.
2. Unggah langsung ke Drive saat foto diterima. Disk kosong sejak awal, tetapi
   gangguan Google menggagalkan kiriman petugas.
3. Drive hanya sebagai salinan, file lokal tidak dihapus. Paling sederhana, tetapi
   tidak memenuhi tujuan mengosongkan disk. Cara 1 berperilaku seperti ini sampai
   skrip hapus dijalankan, jadi pemilik bebas berhenti di sana.

## Setelan
Dibaca lewat `konfigurasi.ambil()`: `.env` di laptop, `/etc/sipantas.env` di server.

| Nama | Isi |
|---|---|
| `DRIVE_CLIENT_ID`, `DRIVE_CLIENT_SECRET` | dari `client_secret.json` |
| `DRIVE_REFRESH_TOKEN` | hasil skrip login |
| `DRIVE_FOLDER_INDUK` | ID folder `SIPANTAS` yang dibuat skrip login |

Semua kosong berarti fitur mati dan aplikasi bekerja seperti sekarang.

`perkakas/drive_masuk.py` dijalankan sekali di laptop. Skrip membuka peramban,
membuat folder `SIPANTAS`, lalu menulis keempat setelan ke file di luar repo.
Nilainya tidak dicetak. Pemilik yang menyalinnya ke server.

## Basis data
Lewat `_tambah_kolom()` di `db.migrasi()`, aman diulang, berlaku di SQLite dan
PostgreSQL. Kolom baru di `foto_lapang` dan `foto_hp`:

| Kolom | Isi |
|---|---|
| `drive_file_id` | ID file; diisi sebelum unggah |
| `drive_status` | NULL (belum), `gagal`, `migrated` |
| `drive_md5` | MD5 yang sudah dicocokkan |
| `drive_letak` | jalur folder di Drive saat ini |
| `drive_waktu` | waktu terverifikasi |

Tabel baru:
- `drive_folder(jalur UNIQUE, folder_id)`: Drive mengizinkan dua folder bernama sama,
  jadi ID folder harus diingat supaya tidak kembar.
- `drive_buang(file_id, dicatat)`: antrean file yang fotonya dihapus di aplikasi.
  Timer memindahkannya ke Sampah Drive. Menghapus foto tidak menunggu Google.

## Susunan di Drive
```
SIPANTAS/
  Foto/
    Hak Milik/2026/00123 - 45-2026/BAP 0048 foto 731.jpg
    Hak Milik/2026/00123 - 45-2026/HP 0048 2026-12-20 0915 foto 88.jpg
    Hak Milik/2026/Tanpa NIB - 45-2026/...
    Belum terhubung/2026/<nomor yang diketik di HP>/...
  Backup/
    sipantas-20261220-0230.db.gz
```
- Jenis hak: nama dari `jenis_hak_dimohon`.
- Tahun: tanggal permohonan, atau tanggal berkas dibuat bila kosong.
- Nomor berkas disertakan karena NIB sering hanya lima angka dan bisa kembar.
  Tanda `/` dan karakter terlarang diganti `-`. Tanpa nomor memakai ID berkas.
- Nama file memuat ID foto, bukan urutan, karena urutan bisa diubah petugas.
- Nama pemohon dan NIK tidak dipakai di nama folder maupun file.
- Bila NIB, nomor, atau hubungan fotonya berubah, timer memindahkan file ke folder
  yang benar. ID file tidak berubah.

## Sinkron: `perkakas/drive_sinkron.py`
Untuk setiap foto yang belum `migrated`:
1. Hitung MD5 lokal. File hilang dicatat gagal, proses lanjut.
2. Bila `drive_file_id` kosong, minta dari `files.generateIds` dan simpan.
3. Unggah dengan ID itu. Jawaban 409 berarti unggahan sebelumnya sudah sampai.
4. Baca `md5Checksum`. Sama: `migrated`. Beda: file itu dibuang ke Sampah, ID
   dikosongkan, status `gagal`, dan dicoba lagi pada putaran berikutnya.
5. Commit per foto, dan tidak ada transaksi terbuka selama mengunggah. Pembaruan
   mencocokkan `id` dan `nama_file`, karena SQLite memakai ulang ID. Bila fotonya
   terhapus di tengah jalan, file Drive masuk `drive_buang`.

Galat 429/5xx diulang dengan jeda menaik. Token ditolak atau kuota penuh
menghentikan proses dengan pesan jelas. Kunci file mencegah dua proses bersamaan.

Opsi: `--dry-run` (tidak mengubah apa pun di Drive maupun basis data),
`--batch-size N`. Ringkasan akhir: sukses, gagal, sisa, total GB. Log memakai ID
foto, bukan data pemohon. `sipantas-drive.timer` menjalankannya tiap 10 menit.

## Hapus file lokal: `perkakas/drive_hapus_lokal.py`
Dijalankan manual, tidak pernah oleh timer. Bawaannya hanya melaporkan; menghapus
perlu `--hapus`. Syarat per file: `migrated`, lebih tua dari 7 hari, MD5 lokal sama
dengan `drive_md5`, dan Drive saat itu juga melaporkan MD5 sama serta file tidak di
Sampah.

## Membaca foto
Satu modul, `berkas/drive_foto.py`, melayani semua pembaca: file lokal bila ada,
selain itu dari Drive. Yang diubah:
- `/foto/<id>` dan `/foto-hp/<id>/gambar`: pemeriksaan izin tetap di depan.
- `foto.ada()`: benar juga bila foto `migrated`.
- `terbitkan.py`: mengambil foto ke folder sementara sebelum merakit BAP. Bila satu
  foto gagal diambil, pencetakan berhenti dengan pesan; BAP tidak boleh diam-diam
  kehilangan foto.
- `foto_hp.pakai()`: membaca lewat modul yang sama.

Daftar foto memakai `thumbnailLink`. Alamatnya hanya berlaku beberapa jam, jadi
tidak disimpan: server mengambil gambarnya dan menyimpannya di `data/foto-kecil/`.
Folder itu boleh dihapus kapan saja. Drive tidak terjangkau: gambar pengganti.

Objek layanan `google-api-python-client` tidak aman dipakai bersama antar-utas,
sedangkan waitress memakai 8 utas, jadi dibuat satu per utas.

## Cadangan basis data
`perkakas/drive_backup.py` mengunggah `.db.gz` terbaru dari `/data/cadangan`, yang
sudah dibuat aman oleh `backup.sh`, lalu mencocokkan MD5. Sesudah itu saja salinan
di `Backup/` yang lebih tua dari 30 hari dihapus. Dijalankan sebagai langkah kedua
`sipantas-backup.service`, bukan di dalam `backup.sh`, karena `perbarui.sh` ikut
memanggil skrip itu dan gangguan Google tidak boleh menggagalkan pembaruan server.
Cadangan S3 tetap jalan.

Cadangan berisi NIK dan hash sandi, jadi akun Drive wajib memakai verifikasi 2 langkah.

## Mengganti akun nanti
`drive.file` hanya memberi akses ke file yang dibuat lewat akun yang login. Akun baru
tidak bisa membaca foto lama. Urutannya: unduh ulang semua foto ke disk dan cocokkan
MD5, kosongkan kolom Drive, login akun baru, lalu sinkron ulang. Unduh ulang itu
disediakan sebagai `drive_sinkron.py --kembalikan`.

## Uji
Drive diganti tiruan di memori; tidak ada uji yang menghubungi Google. Yang wajib:
terputus setelah unggah tidak membuat file kembar, MD5 beda tidak pernah `migrated`,
`--dry-run` tidak mengubah apa pun, skrip hapus menolak setiap syarat yang tidak
terpenuhi, izin melihat foto tetap berlaku, BAP sama dengan foto lokal maupun Drive.
Sesudahnya satu uji nyata dengan foto buatan ke Drive.

## Urutan pemasangan
1. Kolom, login, dan sinkron.
2. Pembacaan dari Drive, thumbnail, dan BAP.
3. Cadangan ke Drive.
4. Skrip hapus. Baru dipakai setelah tahap 2 terbukti jalan di server.

Pemilik menyalin setelan ke `/etc/sipantas.env` dan memasang berkas systemd baru,
karena pemasangan otomatis tidak menyentuh keduanya.

## Paket baru
`google-api-python-client` dan `google-auth-oauthlib` (yang kedua hanya untuk login).
