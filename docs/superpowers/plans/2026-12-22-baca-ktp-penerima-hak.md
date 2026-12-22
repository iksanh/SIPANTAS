# Baca dari KTP di kartu Penerima hak — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Tombol "Baca dari KTP" di kartu Penerima hak yang mengisi `penerima_*` dari KTP.

**Architecture:** `web._baca_ktp(boleh_ubah, tujuan)` merender tombol bertujuan
(`data-baca-ktp="penerima"|"lain"`); `pasangBacaKtp` di app.js dipasang per
tombol dan menulis ke kartu sesuai tujuan. Rute `/unggah/baca-ktp` tidak berubah.

**Tech Stack:** Flask, HTML rakitan web.py, JS polos, unittest.

**Spec:** docs/superpowers/specs/2026-12-22-baca-ktp-penerima-hak-design.md

## Global Constraints
- KTP tidak disimpan; medan file tanpa atribut `name`.
- Tombol hanya bila `boleh_ubah` dan `ocr.TERSEDIA`.

## Review Focus
- Dua tombol di satu halaman: id/selektor harus per kartu, bukan `document.querySelector` tunggal.
- Penerima sudah berisi orang lain -> peringatan "Akan menggantikan".
- Berkas wakaf / Hak Pakai instansi: kartu Penerima hak tetap ada, tombol tetap jalan.
- Enter di pratinjau tidak menyimpan formulir.
- Jenis kelamin hanya untuk penerima (baris Pihak lain tak punya medannya).

---

### Task 1: Tombol di kartu Penerima hak (server)

**Files:** Modify `berkas/web.py` (`_baca_ktp`, kartu penerima); Test `uji/uji_unggah_rute.py` (UjiBacaKtp)

- [ ] Uji gagal: `test_tombol_di_kartu_penerima` — di /berkas/baru dan berkas lama, potongan HTML kartu Penerima hak (dari `data-salin="penerima"`/judul sampai kartu berikut) memuat `data-baca-ktp="penerima"`; Pihak lain memuat `data-baca-ktp="lain"`; medan file tidak ber-`name`. Uji lama `data-baca-ktp>` disesuaikan ke `data-baca-ktp="lain"`.
- [ ] Jalankan, pastikan gagal.
- [ ] Ubah `_baca_ktp(boleh_ubah, tujuan)`; panggil dengan "penerima" setelah Alamat dan "lain" di Pihak lain.
- [ ] Jalankan uji unggah + uji_web, pastikan lulus.

### Task 2: JS per tombol + tujuan penerima

**Files:** Modify `static/app.js` (`pasangBacaKtp`)

- [ ] `pasangBacaKtp` -> loop `[data-baca-ktp]`, cari file/isi sebagai saudara dalam kartu (`.badan`).
- [ ] Tujuan "penerima": kolom + Jenis kelamin (select), tanpa Peran; peringatan bila nama/NIK penerima sekarang berbeda; Masukkan -> `setelMedan(form.elements["penerima_"+k])`, jenis subjek -> perorangan.
- [ ] Verifikasi di peramban dengan DB sementara (memori coba-di-peramban).
