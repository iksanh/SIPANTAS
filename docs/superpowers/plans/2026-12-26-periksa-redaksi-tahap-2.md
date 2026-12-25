# Periksa Redaksi Tahap 2 (Penyamaran) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nama, NIK, nomor, tanggal, dan luas diganti kode, dan petugas dapat melihat persis teks yang kelak dikirim ke AI. Tahap ini belum mengirim apa pun.

**Architecture:** Modul murni `berkas/samaran.py` memecah teks menjadi bagian biasa dan bagian berkode. Rute `/berkas/redaksi/siapkan` dari tahap 1 diperluas, tanpa menyimpan keadaan di server. `app.js` menampilkan pratinjau yang bisa dibuka/ditutup per kata.

**Tech Stack:** Python + Flask, JavaScript biasa, `unittest`. Tidak ada paket baru.

**Spec:** `docs/superpowers/specs/2026-12-26-periksa-redaksi-design.md` (bagian 3 langkah 1, bagian 4, bagian 7)

## Global Constraints

- Tidak ada permintaan ke internet pada tahap ini. Isi `ANTHROPIC_API_KEY` tidak dipakai, hanya dicek terisi atau tidak, dan tidak pernah dikirim ke peramban.
- Data asli tidak dicatat di log dan tidak ditulis ke basis data.
- Jangan membaca `.env`, `uji/emas/`, `data/`, `keluaran/`, `backup/`. Data uji selalu fiktif.
- `pytest` tidak terpasang; pakai `python -m unittest`.
- Tombol «Rapikan spasi» dari tahap 1 tetap bekerja sama persis.
- Batas 20.000 karakter untuk jumlah `isian`, dan 20.000 lagi untuk jumlah data pengenal.
- Commit di `main` hanya setelah pemilik mengizinkan.

## Penyesuaian terhadap rancangan

1. **Kata berhuruf besar yang berurutan tidak digabung menjadi satu kode**, tetapi satu kode per kata. Kalau digabung, membuka typo «Kwitasni» pada «Kwitasni Budi» ikut membuka nama. Nama yang ada di formulir tetap satu kode utuh.
2. **Pasangan kode dan data asli dikirim balik ke peramban petugas**, karena pratinjau harus bisa menunjukkan isi kodenya. Datanya memang sedang diketik petugas itu sendiri. Ke AI tetap tidak dikirim.
3. **Tombol hanya muncul bila `ANTHROPIC_API_KEY` terisi.** Di laptop pemilik tombolnya terlihat; di server belum, jadi petugas tidak melihat fitur setengah jadi.

Rancangan bagian 4 diperbarui sesuai butir 1 dan 2 di Task 4.

## Review Focus

1. Satu kata dari nama di formulir muncul sendiri dengan huruf kecil («dijual budi») → tetap tersamar. (Task 1)
2. Nama menempel dengan titik atau tanda hubung («an.budi», «budi-siti») → tetap tersamar. (Task 1)
3. Nama yang terdiri dari kata umum («Tanah Milik») → frasa utuhnya tersamar, kata «tanah» di tempat lain tidak. (Task 1)
4. Petugas mencoba membuka kata yang terkunci lewat permintaan buatan sendiri → server tetap menyamarkan. (Task 2)
5. Isian diubah saat pratinjau terbuka → pratinjau tidak lagi menggambarkan isian; klik berikutnya memakai isi terbaru. (Task 3)

## Berkas

| Berkas | Perubahan |
|---|---|
| `berkas/samaran.py` | Baru: `samarkan`, `gabung`, `kembalikan`, `tanda` |
| `berkas/kata_umum.py` | Baru: `KATA_UMUM` |
| `berkas/rute/berkas.py` | `siapkan_redaksi` diperluas |
| `berkas/web.py`, `static/app.js`, `static/style.css` | Tombol kedua dan pratinjau |
| `.env.contoh`, `deploy/sipantas.env.contoh` | Baris `ANTHROPIC_API_KEY` berkomentar |
| `uji/uji_samaran.py` | Baru |

---

### Task 1: Penyamaran

**Files:** Create `berkas/samaran.py`, `berkas/kata_umum.py`; Test `uji/uji_samaran.py`

**Interfaces:**
- Consumes: `aiw.BULAN`
- Produces:
  - `samarkan(isian, nama=(), lain=(), buka=(), tutup=()) -> (list[list[dict]], dict[str, str])`. Tiap isian menjadi daftar bagian: `{"teks": str}`, `{"teks": str, "asing": True}`, atau `{"kode": str, "asli": str, "kunci": bool}`. Unsur kedua: kode → teks asli.
  - `gabung(bagian) -> str`; `kembalikan(teks, peta) -> str`
  - `tanda(daftar_teks: list[str]) -> str`: SHA-256 heksadesimal dari JSON daftarnya
  - `kata_umum.KATA_UMUM: frozenset[str]`, semuanya huruf kecil

- [ ] **Step 1: Tulis uji yang gagal.** `samar(teks, **kw)` = `gabung` dari hasil satu isian.

```python
NAMA = ["Budi Santoso", "Tanah Milik"]
KASUS = [
 ("Tanah di beli oleh Budi Santoso dari Siti Aminah berdasarkan AJB No. 12/2005 tgl 3 Mei 2005",
  "Tanah di beli oleh [NAMA_1] dari [NAMA_2] [NAMA_3] berdasarkan AJB No. [ANGKA_1] tgl [TANGGAL_1]"),
 ("dijual budi kepada BUDI  SANTOSO (alm)", "dijual [NAMA_1] kepada [NAMA_2] (alm)"),
 ("an.budi dan budi-siti", "[NAMA_1] dan [NAMA_2]"),
 ("seluas 1.289 m² (seribu dua ratus delapan puluh sembilan meter persegi)", "seluas [ANGKA_1]"),
 ("NIK 7501010101010001, No.593/AJB/XII/2005.", "NIK [ANGKA_1], [ANGKA_2]."),
 ("tanggal 03-05-2005 dan 12 Pebruari 1990", "tanggal [TANGGAL_1] dan [TANGGAL_2]"),
 ("TANAH DIKUASAI HASAN SAMAN", "TANAH DIKUASAI [NAMA_1] [NAMA_2]"),
 ("lihat [NAMA_1] di surat", "lihat [ANGKA_1] di surat"),       # mirip kode
 ("Desa Tanah Milik, tanah kering", "Desa [NAMA_1], tanah kering"),
]
# test_kasus: samar(asal, nama=NAMA) == harap, dan kembalikan(...) == asal
# test_nilai_sama_kode_sama: dua isian memuat "Rahmat" -> kode yang sama; "RAHMAT" kode lain
# test_alamat_hanya_kata_khusus: lain=["Jalan Mawar"], "jalan ke mawar" -> "jalan ke [NAMA_1]"
# test_huruf_kecil_tak_dikenal_ditandai: "oleh ahmad" -> bagian {"teks": "ahmad", "asing": True}
# test_tutup: tutup=["ahmad"] -> [NAMA_1] dengan kunci False
# test_buka: "Kwitasni asli", buka=["kwitasni"] -> teks tetap, asing True
# test_buka_tidak_menembus_kunci: buka=["budi", "budi santoso", "12/2005"] pada kasus pertama
#   -> hasilnya sama dengan harapan kasus pertama
# test_acak: random.seed(4), 20.000 teks dari potongan ["Budi","budi","Santoso"," ","12","/","(",
#   "satu",")","[NAMA_1]","[",".",",","Mei","2005","x","-","\n"], nama=["Budi Santoso"]:
#   kembalikan == asal; di luar kode tidak ada \d dan tidak ada kata utuh "budi"
# test_kata_umum_bukan_nama: tidak satu pun dari 40 nama lazim (Ahmad, Siti, Budi, Hasan, Rahmat,
#   Yusuf, Sri, Dewi, Wati, Aminah, Abdul, Fatma, Ratna, Agus, Rizal, Adam, Husain, Ibrahim, Ismail,
#   Umar, Usman, Ali, Zainal, Hamid, Karim, Salma, Nur, Indah, Mulyadi, Suparman, Hadi, Joko,
#   Bambang, Kartini, Lestari, Maryam, Musa, Idris, Yunus, Haris) ada di KATA_UMUM
# test_kalimat_lazim_tidak_ramai: 10 kalimat riwayat/dokumen fiktif berejaan benar tanpa nama
#   -> tidak ada kode NAMA dan tidak ada bagian "asing"
```

- [ ] **Step 2: Jalankan, pastikan gagal.** `python -m unittest uji.uji_samaran` → `ImportError`.

- [ ] **Step 3: Tulis `KATA_UMUM`** dengan tangan, dikelompokkan: kata sambung dan depan; kata kerja peralihan tanah beserta imbuhannya; jenis surat dan singkatannya (AJB, KTP, KK, SPPT, PBB, SHM, NIK, NIB); jabatan dan lembaga (camat, lurah, notaris, PPAT, kantor); keadaan dan batas tanah; satuan termasuk `m²`; bulan dari `aiw.BULAN`; bilangan. Kata yang juga lazim menjadi nama orang tidak dimasukkan.

- [ ] **Step 4: Tulis `samaran.py`.** Urutan pola menentukan hasil, jadi dipakai persis:

```python
KODE = r"\[(?:NAMA|TANGGAL|ANGKA)_\d+\]"
# _BULAN = gabungan kunci aiw.BULAN; _BIL = nol..sembilan, sepuluh, sebelas, belas, puluh,
# seratus, ratus, seribu, ribu, juta, koma, meter, persegi
TANGGAL = rf"\b\d{{1,2}}(?:\s+(?:{_BULAN})\s+|\s*[-/.]\s*\d{{1,2}}\s*[-/.]\s*)\d{{2,4}}\b"
ANGKA = (r"[^\s()\[\],;:]*\d(?:[^\s()\[\];:]*[^\s()\[\];:.,])?"
         rf"(?:(?:\s*m[²2]?)?\s*\((?:\s*(?:{_BIL}))+\s*\))?")       # terbilang ikut
KATA = r"[^\W\d_]+(?:['’.\-][^\W\d_]+)*"
# satu regex: kode-mirip | frasa nama (terpanjang dulu, \s+ antarkata, (?<!\w)…(?!\w)) |
#             TANGGAL | ANGKA | KATA, dengan re.I
```

  Aturan untuk `KATA`, berurutan. «Potongan» = kata utuh dan pecahannya pada `' ’ . -`:
  1. ada potongan yang termasuk kata terkunci → NAMA, `kunci: True`;
  2. ada potongan di `tutup` → NAMA, `kunci: False`;
  3. kata utuh atau semua potongannya ada di `KATA_UMUM` → teks biasa;
  4. memuat huruf besar dan tidak ada di `buka` → NAMA, `kunci: False`;
  5. selain itu → teks dengan `asing: True`.

  Kata terkunci = potongan minimal 3 huruf dari `nama` dan `lain` yang bukan kata umum. Frasa hanya dari `nama`, minimal 3 huruf. Kode-mirip dan angka menjadi `ANGKA`; semua selain KATA terkunci. Kode dinomori per jenis dan dipakai ulang untuk teks asli yang persis sama di seluruh permintaan.

- [ ] **Step 5: Jalankan lagi** → `OK`. Tambahkan imbuhan yang kurang ke `KATA_UMUM` bila `test_kalimat_lazim_tidak_ramai` gagal, bukan melonggarkan aturannya.

### Task 2: Rute

**Files:** Modify `berkas/rute/berkas.py`, `.env.contoh`, `deploy/sipantas.env.contoh`; Test `uji/uji_samaran.py`

**Interfaces:**
- Consumes: Task 1; `redaksi.rapikan`; tabel `ref_desa`, `ref_desa_pejabat`, `ref_kecamatan`
- Produces: `POST /berkas/redaksi/siapkan`. Medan baru: `samar=1`, `kenal_nama`, `kenal_lain`, `buka`, `tutup` (semuanya kecuali `samar` berulang). Dengan `samar=1` tiap isian mendapat `"bagian"`, dan jawabannya mendapat `"tanda"`. Tanpa `samar`, jawaban tahap 1 tidak berubah. `referensi.nama_tempat_dan_pejabat(k) -> list[str]`.

- [ ] **Step 1: Tulis uji yang gagal** (`UjiRute(DasarWeb)`):

```python
# test_tanpa_samar_seperti_tahap_1: jawaban == {"isian": [{"nomor": 0, "rapi": "a b"}]}
# test_samar_sesudah_rapi: isian "oleh Budi  Santoso ,lalu", kenal_nama "Budi Santoso"
#   -> gabung(bagian) == "oleh [NAMA_1], lalu"
# test_nama_referensi_tersamar: sisipkan pejabat desa "Karta Uji" ke basis data sementara,
#   isian "surat dari karta uji" -> "surat dari [NAMA_1]" dengan kunci True
# test_buka_tidak_menembus_kunci: kenal_nama dan buka sama-sama "Budi" -> tetap kode
# test_tanda_mengikuti_teks_samar: permintaan sama -> tanda sama; tutup satu kata -> tanda berbeda
# test_pengenal_terlalu_panjang: kenal_lain 20.001 karakter -> 413 dengan "galat"
```

- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Perluas `siapkan_redaksi`.** `tanda` dihitung dari `gabung` tiap isian, menurut urutan kiriman. Kedua contoh env mendapat baris berkomentar `# ANTHROPIC_API_KEY=` dengan keterangan bahwa kosong berarti tombol AI tidak tampil.
- [ ] **Step 4: Jalankan** `python -m unittest uji.uji_samaran uji.uji_redaksi` → `OK`.

### Task 3: Pratinjau

**Files:** Modify `berkas/web.py`, `static/app.js`, `static/style.css`; Test `uji/uji_samaran.py`

**Interfaces:**
- Consumes: jawaban Task 2; `pasangRedaksi`, `ISIAN_REDAKSI`, `escOcr`
- Produces: `redaksi.ai_siap() -> bool` (setelan terisi); atribut `data-redaksi-samar`; `PENGENAL_REDAKSI` di `app.js`

- [ ] **Step 1: Tulis uji yang gagal.** Setelan dialihkan lewat `os.environ` di tiap uji, supaya `.env` di laptop tidak berpengaruh:

```python
# test_tombol_ikut_setelan: "" -> 0 tombol data-redaksi-samar di /berkas/baru; "uji" -> 2
# test_kunci_tidak_bocor: setelan "rahasia-uji-123" -> teks itu tidak ada di HTML
# test_medan_pengenal_ada: tiap nama medan ini ada di /berkas/baru DAN di static/app.js:
#   penerima_nama, kuasa_nama, lain_nama, bh_wakil_nama, bh_notaris, pendapat_nama, sk_pejabat_nama,
#   penerima_alamat, penerima_ttl, lain_alamat, lain_ttl, bh_kedudukan,
#   batas_utara, batas_timur, batas_selatan, batas_barat
```

- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Tambah tombol** «Periksa redaksi (AI)» di `_kartu_redaksi` bila `redaksi.ai_siap()`.
- [ ] **Step 4: Tulis pratinjaunya:**
  - `PENGENAL_REDAKSI.nama` = tujuh medan nama di atas, `bh_nama` bila ada, dan `[name^="baku_pejabat_"]`; `.lain` = sisanya, `jalan`, dan `[name^="baku_wilayah_pejabat_"]`. Nilai kosong tidak dikirim.
  - Tiap isian yang tidak kosong tampil sebagai satu baris `white-space:pre-wrap`. Kode terkunci: label abu dengan `title` berisi teks aslinya. Kode tak terkunci: tombol, klik → masuk `buka`. Kata `asing`: tombol berwarna ingat, klik → masuk `tutup`; bila kata itu ada di `buka`, klik menghapusnya dari `buka`. Begitu pula sebaliknya untuk `tutup`.
  - Tiap klik meminta `siapkan` lagi dengan isi formulir terbaru. Jawaban yang datang terlambat dari permintaan sebelumnya diabaikan. `buka`/`tutup` dikosongkan saat tombol utama ditekan.
  - Keterangan di atas daftar: «Teks inilah yang nanti dikirim ke AI. Belum ada yang dikirim.» Kata asing dijelaskan: «Kata berwarna tidak dikenal: klik bila itu nama orang atau tempat.»
  - Tombol «Kirim ke AI» tampil mati dengan keterangan «tersedia di tahap berikutnya», dan «Batal».
  - Penanganan sesi habis sama dengan tahap 1. Semua teks lewat `escOcr`.
- [ ] **Step 5: Jalankan** `python -m unittest uji.uji_samaran uji.uji_redaksi` → `OK`; `node --check static/app.js` tanpa galat.

### Task 4: Pemeriksaan akhir

- [ ] **Step 1: Uji lama.** `uji_web` dibagi tiga menurut kelas dan dijalankan bersamaan dengan `uji_samaran`, `uji_redaksi`, dan `uji_riwayat_teks`; masing-masing memakai folder sementara sendiri. Harapan: semua `OK`, `uji_web` tetap 215 uji.
- [ ] **Step 2: Coba di peramban** dengan basis data sementara, `ANTHROPIC_API_KEY=uji`, dan data fiktif:
  - nama yang baru diketik di tab Pihak dan belum disimpan → tersamar di pratinjau;
  - klik kode tak terkunci → terbuka; klik lagi → tersamar; kode terkunci tidak bisa diklik;
  - klik kata asing → menjadi kode di semua isian;
  - catatan jaringan: hanya ada permintaan ke `127.0.0.1`;
  - setelan kosong → tombol AI tidak ada, «Rapikan spasi» tetap bekerja.
- [ ] **Step 3: Perbarui rancangan** bagian 4 sesuai «Penyesuaian terhadap rancangan» butir 1 dan 2.
- [ ] **Step 4: Satu pemeriksa terpisah** meninjau diff, dengan perhatian pada data asli yang bisa lolos.
- [ ] **Step 5: Jelaskan diff dalam 5 poin**, lalu tanyakan izin commit dan push.
