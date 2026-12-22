# Baca dari KTP di kartu Penerima hak — rancangan singkat

**Tujuan.** Petugas mengisi kartu Penerima hak (tab Pihak, /berkas/{id} dan
/berkas/baru) dari foto/scan KTP, atau gambar lain berlabel sama (fotokopi KTP,
KTP digital, biodata Dukcapil), sekali klik, tanpa lewat Unggah dokumen.

**Sasaran.**
- Tombol "Baca dari KTP" di kartu Penerima hak, di bawah Alamat.
- Pratinjau yang bisa dibetulkan: Nama, NIK, TTL, Jenis kelamin, Pekerjaan,
  Alamat, plus peringatan pembaca (NIK vs TTL/jenis kelamin).
- Bila kartu sudah berisi orang lain (NIK/nama beda): peringatan
  "Akan menggantikan …" sebelum Masukkan.
- Masukkan mengisi `penerima_*`, Jenis subjek -> perorangan; penyimpanan lewat
  tombol Simpan biasa.

**Bukan sasaran.** Mengubah pengurai KTP (`baca/jenis/ktp.py`); menyimpan KTP.

**Batasan.** KTP tidak disimpan ke disk/DB dan tidak dicatat di log (keputusan
pemilik, lihat 2026-12-21-baca-ktp-pihak-lain-design.md). Tombol hanya bagi yang
boleh mengubah berkas dan bila OCR terpasang.

**Pendekatan.**
1. *(dipilih)* Pakai ulang rute `/unggah/baca-ktp` dan `pasangBacaKtp`; tombol
   diberi tujuan (`data-baca-ktp="penerima"` / `"lain"`), JS dipasang per tombol.
   Tidak ada rute baru, tidak ada duplikasi.
2. Salin JS menjadi fungsi kedua khusus penerima — lebih cepat, tapi dua salinan
   yang harus dirawat bersama.
3. Arahkan petugas ke kartu Unggah dokumen — sudah bisa, tapi jalurnya panjang
   dan menyimpan KTP.

**Diserahkan ke pembangun.** Tata letak pratinjau mengikuti yang di Pihak lain.
