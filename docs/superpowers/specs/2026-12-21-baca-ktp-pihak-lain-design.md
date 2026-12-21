# Tombol "Baca dari KTP" di kartu Pihak lain — desain singkat

Tanggal: 2026-12-21. Disetujui pemilik di percakapan.

## Maksud
Petugas tidak perlu mengetik ulang identitas pihak lain (saksi, wakif, nazhir, ahli
waris, dll.) satu per satu. Di tab **Pihak** (Berkas baru dan berkas yang sudah ada),
kartu **Pihak lain** mendapat tombol **"Baca dari KTP"** di samping "+ Tambah pihak".

## Tujuan
- Pilih foto/scan KTP (JPG, PNG, PDF; di HP bisa langsung memotret) → server membaca →
  pratinjau: gambar KTP kecil, tabel Nama/NIK/TTL/Pekerjaan/Alamat yang bisa diedit,
  pilihan Peran, peringatan pembaca (NIK tidak cocok dsb.), tombol **Masukkan** dan **Batal**.
- **Masukkan**: baris pihak lain dengan NIK atau nama yang sama diperbarui; kalau tidak ada,
  baris baru ditambahkan. Masuk ke berkas baru saat **Simpan** ditekan, seperti isian lain.
- KTP tidak terbaca (NIK dan nama kosong) → pesan "KTP tidak terbaca — coba foto lebih
  terang dan tegak", tidak ada baris yang ditambah.

## Bukan tujuan
- Tombol yang sama untuk Penerima hak (tidak diminta).
- Mengubah kartu "Unggah dokumen" yang sudah ada (tetap menyimpan unggahannya).

## Anti-tujuan (keputusan pemilik)
- **KTP tidak disimpan.** "KTP jangan di simpan ya cukup untuk baca saja, kalau sudah
  selesai hapus." Rute baru tidak menulis ke disk maupun basis data: file dibaca di memori
  (`ocr.baca`), diurai (`baca/jenis/ktp.urai`), dan jawabannya hanya JSON hasil bacaan.
  Gambar pratinjau dibuat di browser dari file pilihan petugas, bukan dari server.
  Isi teks dan NIK tidak ditulis ke log.

## Batasan
- OCR tetap di server sendiri (rapidocr), tidak ada layanan luar.
- Fetch dari app.js menerima JSON dengan kode `galat`, seperti rute unggah lain.
- Perlu uji yang gagal sebelum perubahan (CLAUDE.md backend).

## Pendekatan
1. **Rute baru `POST /unggah/baca-ktp` yang tidak menyimpan apa pun** (dipilih). Memakai
   pembaca dan pengurai KTP yang sudah ada; satu rute, satu pemasangan JS.
2. Memakai `/unggah` + `/unggah/dok/<id>/ekstrak` yang sudah ada — ditolak: keduanya
   menyimpan file dan baris `unggahan_dokumen`, bertentangan dengan keputusan pemilik.
3. OCR di browser (Tesseract.js yang sudah dipakai kartu OCR lama) — ditolak: memuat
   skrip dari CDN dan hasilnya lebih lemah daripada rapidocr di server.

## Rincian
- Hak akses: pengguna yang masuk (siapa pun boleh membuat berkas baru). Rute tidak
  menyentuh berkas mana pun, jadi tidak perlu `berkas_id`.
- PDF berhalaman banyak: halaman pertama yang berisi NIK yang dipakai; kalau tidak ada,
  halaman pertama.
- Jenis kelamin hasil bacaan tidak dimasukkan ke baris pihak lain (barisnya tidak punya
  kolom itu), tetapi tetap dipakai pemeriksa NIK.

## Diserahkan ke pembangun
Tata letak pratinjau mengikuti gaya kartu unggah yang ada (`style.css`).
