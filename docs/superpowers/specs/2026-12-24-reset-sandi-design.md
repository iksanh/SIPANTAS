# Reset kata sandi petugas oleh admin

Disetujui pemilik 2026-12-24.

**Mengapa.** Petugas yang lupa kata sandinya tidak bisa ditolong: mengganti
sandi butuh sandi lama, dan yang tersimpan hanya hash-nya.

**Perilaku**
- Pengaturan → Pengguna: tiap baris punya isian kata sandi baru dan tombol Reset.
- Hanya admin; akun sendiri tetap lewat "Ubah kata sandi saya".
- Minimal 8 karakter. Aturan di formulir lain tidak berubah.
- Semua sesi web dan token HP akun itu dicabut, dan jeda "salah 5 kali" di HP
  dihapus. Foto yang belum terkirim tetap di HP dan dikirim sesudah masuk lagi.
- Kata sandi tidak pernah ditampilkan ulang atau ditaruh di alamat.

**Pendekatan lain yang ditolak.** Sandi acak buatan sistem yang ditampilkan
sekali: lebih kuat, tetapi lebih sulit disampaikan dan diketik di HP.
