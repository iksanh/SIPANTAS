# Menyisipkan dokumen di antara slot Dokumen baku

Disetujui pemilik 2026-12-24.

**Mengapa.** Menyeret dokumen ke slot terisi selalu menukar isinya. Petugas ingin
menyusun dokumen tambahan di sela dokumen baku tanpa mengganggu yang sudah ada.

**Perilaku**
- Lepas di paruh atas/bawah slot terisi (atau sisipan lain): disisipkan di situ.
- Lepas di tengah slot kosong: mengisi slot itu; di tepinya: disisipkan.
- Isi slot baku yang dilepas di sela slot lain menjadi sisipan, slotnya kosong.
- Bertukar hanya lewat menu ⇄; menu itu juga punya "Sisipkan setelah …".
- Urutan slot tetap. Slot rinci tetap hanya menerima, saat kosong.
- Berkas lama tidak berubah.

**Penyimpanan.** Kolom `dokumen_pendukung.setelah`: kosong = kartu Dokumen
tambahan, `awal` = sebelum slot pertama, selain itu kategori slot yang diikutinya.
`urut` tetap urutan cetak, jadi pencetakan tidak berubah. Slot yang tidak berlaku
untuk jenis haknya diperlakukan sebagai kosong.

**Pendekatan lain yang ditolak.** Menyimpulkan posisi dari `urut` saja: sisipan
berpindah tempat bila slot di dekatnya kosong. Satu daftar bebas urut: kalimat
otomatis Risalah/SK membaca slot tertentu.

**Batas.** SPPF dan surat kuasa dicetak template lewat penandanya sendiri,
sesudah daftar dokumen; posisi cetaknya tidak mengikuti susunan di layar.
