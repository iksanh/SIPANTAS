# Tombol "Baca dari KTP" di Pihak lain — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tombol "Baca dari KTP" di kartu Pihak lain yang membaca foto/scan KTP di server tanpa menyimpannya, lalu mengisi satu baris pihak lain.

**Architecture:** Rute baru `POST /unggah/baca-ktp` di `berkas/rute/unggah.py` memanggil `ocr.baca` (di memori) dan `baca.jenis.ktp.urai`, lalu menjawab JSON. Tidak ada tulisan ke disk atau DB. `web.py` menambah tombol + wadah pratinjau di kartu Pihak lain; `app.js` (`pasangBacaKtp`) mengirim file, menampilkan pratinjau yang bisa diedit, dan memakai `barisLain()` yang sudah ada untuk mengisi baris.

**Tech Stack:** Flask, rapidocr/pypdfium2 (sudah ada), JS tanpa kerangka, unittest.

**Spec:** `docs/superpowers/specs/2026-12-21-baca-ktp-pihak-lain-design.md`

## Global Constraints

- KTP tidak disimpan: rute tidak memanggil `unggah.simpan`, tidak menulis file, tidak menulis tabel apa pun, dan tidak me-log teks/NIK.
- Jawaban gagal selalu JSON `{"galat": "..."}` (app.js mengenali `galat`).
- Pesan tak terbaca persis: `KTP tidak terbaca — coba foto lebih terang dan tegak.`
- File yang diterima: JPG, PNG, PDF (batas dari `ocr.BATAS_BITA`).
- Teks UI dan komentar bahasa Indonesia.
- Uji dijalankan: `python -m unittest discover -s uji -t . -p "uji_*.py"`; kegagalan di `uji_dokumen` dan `uji_konteks` diabaikan.

## Review Focus

1. PDF berhalaman banyak dengan KTP bukan di halaman 1 → yang dipakai halaman pertama yang berisi baris NIK. (Uji di Task 1.)
2. Foto yang bukan KTP (dokumen lain) → 422 dengan pesan tak terbaca, bukan pihak kosong. (Uji di Task 1.)
3. Pengguna belum masuk → tidak mendapat 200. (Uji di Task 1.)
4. Menekan "Baca dari KTP" lalu "Masukkan" dua kali untuk orang yang sama → baris yang sama diperbarui, bukan dobel (ditangani `barisLain`; diperiksa manual di Task 3).
5. Paket OCR belum terpasang → 503 dengan `ocr.PESAN_PASANG`. (Uji di Task 1.)

---

### Task 1: Rute `POST /unggah/baca-ktp`

**Files:**
- Modify: `berkas/rute/unggah.py`
- Test: `uji/uji_unggah_rute.py` (kelas baru `UjiBacaKtp(Dasarunggah)`)

**Interfaces:**
- Produces: `POST /unggah/baca-ktp`, form multipart field `berkas` (file).
  - 200: `{"pihak": {"nama","nik","ttl","jenis_kelamin","pekerjaan","alamat"}, "peringatan": [str]}`
  - 400: file tidak ada / `ocr.GalatBaca` (pesan dari GalatBaca)
  - 422: nama dan NIK kosong → pesan tak terbaca
  - 503: `ocr.TERSEDIA` False → `ocr.PESAN_PASANG`

- [ ] **Step 1: Write the failing tests** di `uji/uji_unggah_rute.py`, helper `baca(self, klien, isi, nama="ktp.pdf")` yang mem-POST ke `/unggah/baca-ktp`:
  - `test_ktp_terbaca`: `c.pdf_teks([c.TEKS_KTP])` → 200; `pihak["nik"] == "7503074512900001"`, `pihak["nama"] == "SITI AMINAH"`, `peringatan == []`.
  - `test_ktp_di_halaman_kedua`: `c.pdf_teks([c.TEKS_SPPF, c.TEKS_KTP])` → `pihak["nik"] == "7503074512900001"`.
  - `test_tidak_menyimpan_apa_pun`: catat `COUNT(*)` tabel `unggahan` dan `unggahan_dokumen` serta `os.listdir(unggah.DIR_UNGGAHAN)` sebelum; sesudah satu baca yang sukses, ketiganya sama.
  - `test_bukan_ktp`: `c.pdf_teks([c.TEKS_SPPF])` → 422, `galat == "KTP tidak terbaca — coba foto lebih terang dan tegak."`.
  - `test_bukan_gambar`: isi `b"halo"`, nama `ktp.txt` → 400, ada `galat`.
  - `test_tanpa_file`: POST tanpa `berkas` → 400.
  - `test_ocr_belum_terpasang`: `mock.patch.object(ocr, "TERSEDIA", False)` → 503, `galat == ocr.PESAN_PASANG`.
  - `test_perlu_masuk`: `self.klien()` (tanpa masuk) → status bukan 200.

- [ ] **Step 2: Run to verify they fail**
  Run: `python -m unittest uji.uji_unggah_rute -k BacaKtp -v`
  Expected: FAIL (404 untuk rute yang belum ada).

- [ ] **Step 3: Implement `baca_ktp()` di `berkas/rute/unggah.py`** (`@bp.post("/unggah/baca-ktp")`): cek `ocr.TERSEDIA` → baca `request.files["berkas"]` ke bytes → `ocr.baca(nama, isi)` (tangkap `GalatBaca` → 400) → pilih halaman pertama yang punya baris cocok `ktp._POLA["nik"]` (atau jadikan helper publik `ktp.ada_nik(teks)`), selain itu halaman 1 → `ktp.urai(teks)` → kalau `nama` dan `nik` keduanya kosong → 422; selain itu `{"pihak": hasil["pihak"][0], "peringatan": hasil["peringatan"]}`. Tambahkan satu kalimat docstring modul bahwa rute ini tidak menyimpan.

- [ ] **Step 4: Run tests**
  Run: `python -m unittest uji.uji_unggah_rute uji.uji_unggah_ktp -v`
  Expected: semua PASS.

- [ ] **Step 5: Commit**
  `git commit -m "Rute baca-ktp: baca KTP di memori tanpa menyimpan" -- berkas/rute/unggah.py berkas/baca/jenis/ktp.py uji/uji_unggah_rute.py`

### Task 2: Tombol dan wadah pratinjau di kartu Pihak lain

**Files:**
- Modify: `berkas/web.py` (blok `p_pihak`, kartu `ks('lain', 'Pihak lain')`)
- Test: `uji/uji_unggah_rute.py` (kelas `UjiBacaKtp`)

**Interfaces:**
- Produces (dipakai Task 3), di dalam `.badan` kartu Pihak lain, setelah tombol `+ Tambah pihak`:
  - `<button type="button" class="btn kecil" data-baca-ktp>Baca dari KTP</button>`
  - `<input type="file" accept="image/jpeg,image/png,application/pdf" data-baca-ktp-file hidden>` (tanpa `name`, supaya tidak ikut Simpan)
  - `<div data-baca-ktp-isi aria-live="polite"></div>`
  - Hanya muncul bila `ocr.TERSEDIA`.

- [ ] **Step 1: Write the failing tests**
  - `test_tombol_ada_di_berkas_baru`: `GET /berkas/baru` (admin) memuat `data-baca-ktp>Baca dari KTP` dan `data-baca-ktp-file`; potongan `<input ... data-baca-ktp-file` tidak memuat `name=`.
  - `test_tombol_ada_di_berkas_lama`: `self.buat_berkas(...)` lalu `GET /berkas/<id>` memuat `data-baca-ktp`.
  - `test_tombol_hilang_tanpa_ocr`: dengan `ocr.TERSEDIA` False, `/berkas/baru` tidak memuat `data-baca-ktp`.

- [ ] **Step 2: Run to verify they fail**
  Run: `python -m unittest uji.uji_unggah_rute -k tombol -v` → FAIL.

- [ ] **Step 3: Implement** markup di atas dalam f-string kartu Pihak lain, digabung kondisional `ocr.TERSEDIA` (impor `from .baca import ocr` bila belum).

- [ ] **Step 4: Run** `python -m unittest uji.uji_unggah_rute uji.uji_web -v` → PASS.

- [ ] **Step 5: Commit** `git commit -m "Tombol Baca dari KTP di kartu Pihak lain" -- berkas/web.py uji/uji_unggah_rute.py`

### Task 3: `pasangBacaKtp()` di app.js

**Files:**
- Modify: `static/app.js` (fungsi baru dekat `pasangUnggah`, dipanggil di samping `pasangUnggah();`)
- Modify (bila perlu): `static/style.css` untuk `.baca-ktp` (gambar kecil di kiri, tabel di kanan; tumpuk di layar sempit)

**Interfaces:**
- Consumes: markup Task 2; rute Task 1; `barisLain(form, {nama, nik})`, `setelMedan(el, nilai)`, `escOcr`, `daftarIngat({peringatan})`, opsi peran dari `[data-dinamis="lain"] template [name="lain_peran"]`.

Perilaku:
1. Klik `[data-baca-ktp]` → `fileInput.click()`. Saat `change`: tombol `disabled` + kelas `sibuk`, pesan "Membaca KTP…".
2. `fetch("/unggah/baca-ktp", POST FormData{berkas, _csrf dari form.elements._csrf})`, penanganan galat sama dengan `minta()` di `pasangUnggah` (401 → "Sesi habis…", JSON `galat` → tampilkan sebagai pesan `galat`).
3. Sukses → pratinjau dalam `[data-baca-ktp-isi]`: gambar dari `URL.createObjectURL(file)` bila file gambar (PDF: tanpa gambar); `daftarIngat`; input yang bisa diedit untuk Nama, NIK, Tempat/tgl lahir, Pekerjaan, Alamat (nilai dari `pihak`); select Peran (opsi dari template); tombol **Masukkan** (`btn utama kecil`) dan **Batal** (`btn kecil`).
4. **Masukkan** → `b = barisLain(form, {nama, nik})` dari nilai yang sudah diedit; isi `lain_peran`, `lain_nama`, `lain_nik`, `lain_ttl`, `lain_pekerjaan`, `lain_alamat` lewat `setelMedan`; kosongkan wadah; pesan singkat "Data KTP dimasukkan. Tekan Simpan untuk menyimpan."; fokus ke `lain_nama` baris itu.
5. **Batal** atau selesai → `URL.revokeObjectURL`, kosongkan `fileInput.value` (file tidak tertahan di halaman).

- [ ] **Step 1: Implement** `pasangBacaKtp()` dan panggil di inisialisasi.
- [ ] **Step 2: Verifikasi manual** di server lokal (`jalankan.bat`), Berkas baru → tab Pihak:
  - PNG dari `uji.contoh_unggah.png_teks(TEKS_KTP)` → pratinjau berisi SITI AMINAH / 7503074512900001, gambar tampil; Masukkan → baris pihak lain terisi; Simpan → pihak tersimpan.
  - Ulangi dengan file yang sama → baris yang sama diperbarui, tidak dobel.
  - PDF SPPF → pesan tak terbaca, tidak ada baris baru.
  - Folder unggahan tidak bertambah file.
- [ ] **Step 3: Jalankan seluruh uji** `python -m unittest discover -s uji -t . -p "uji_*.py"` → tidak ada kegagalan baru di luar `uji_dokumen`/`uji_konteks`.
- [ ] **Step 4: Commit** `git commit -m "app.js: Baca dari KTP mengisi baris Pihak lain" -- static/app.js static/style.css`
