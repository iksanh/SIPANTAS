# Periksa Redaksi Tahap 1 (Perapian Spasi) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tombol «Rapikan spasi» di tab Riwayat dan tab Dokumen yang merapikan spasi dan tanda baca tanpa AI, dengan pratinjau sebelum diterapkan.

**Architecture:** Fungsi murni `redaksi.rapikan` di server, dibungkus satu rute yang tidak menulis ke basis data. `app.js` mengirim isian, menampilkan lama/baru, lalu mengisi formulir. Penyimpanan tetap lewat Simpan.

**Tech Stack:** Python + Flask, JavaScript biasa, `unittest`. Tidak ada paket baru.

**Spec:** `docs/superpowers/specs/2026-12-26-periksa-redaksi-design.md` (bagian 3, 6, 7; tahap 1 di bagian 11)

## Global Constraints

- Tidak ada teks yang dikirim ke luar server dan tidak ada API key yang dibaca pada tahap ini.
- Jangan membaca `uji/emas/`, `data/`, `keluaran/`, `backup/`. Data uji selalu fiktif.
- `pytest` tidak terpasang; pakai `python -m unittest`.
- Rute tidak menulis ke basis data dan tidak mencatat isi teks di log.
- Batas 20.000 karakter untuk jumlah semua isian dalam satu permintaan.
- Kata yang mengandung angka tidak diubah. Ganti baris dipertahankan.
- Yang diperiksa hanya `riwayat_uraian`, `riwayat_bukti`, textarea `baku_<kategori>`, dan `dokumen_uraian`.
- Commit hanya setelah pemilik memintanya, langsung di `main`.

## Review Focus

1. Peramban mengubah ganti baris menjadi `\r\n` saat mengirim formulir → teks berbaris banyak yang sudah rapi tidak boleh dilaporkan berubah. (Task 1)
2. Titik-titik isian seperti `oleh ...... sejak` → tetap apa adanya. (Task 1)
3. Spasi tak terlihat (NBSP, tab) hasil salin dari Word → menjadi satu spasi biasa. (Task 1)
4. Isian kosong di tengah → nomor hasil tetap cocok dengan isian asalnya. (Task 2)
5. Isian diketik ulang atau barisnya dihapus saat pratinjau terbuka → dilewati, tidak ditimpa. (Task 3)

## Berkas

| Berkas | Perubahan |
|---|---|
| `berkas/redaksi.py` | Baru: `BATAS_TEKS`, `rapikan` |
| `berkas/rute/berkas.py` | Rute `POST /berkas/redaksi/siapkan` |
| `berkas/web.py` | `_kartu_redaksi`, dipasang di dua tab |
| `static/app.js` | `pasangRedaksi` |
| `static/style.css` | Gaya pratinjau |
| `uji/uji_redaksi.py` | Baru |

---

### Task 1: Fungsi perapian

**Files:** Create `berkas/redaksi.py`; Test `uji/uji_redaksi.py`

**Interfaces:**
- Produces: `redaksi.BATAS_TEKS = 20000`; `redaksi.rapikan(teks: str | None) -> str`

- [ ] **Step 1: Tulis uji yang gagal**, kelas `UjiRapikan(unittest.TestCase)`, satu metode berisi tabel dengan `subTest`, plus dua metode terpisah:

```python
KASUS = [
    ("Tanah  di beli oleh A ", "Tanah di beli oleh A"),   # ejaan bukan urusan tahap ini
    ("Tanah\u00a0\tmilik A", "Tanah milik A"),
    ("a ,b ;c", "a, b; c"),
    ("dibeli A,lalu dijual", "dibeli A, lalu dijual"),
    ("( alm )", "(alm)"),
    ("Nama : Ahmad", "Nama: Ahmad"),
    ("luas 1.289 m² , AJB No. 12/2005 .", "luas 1.289 m², AJB No. 12/2005."),
    ("harga 1,5 ,tanggal", "harga 1,5, tanggal"),
    ("A/12,B", "A/12,B"),
    ("oleh ...... sejak", "oleh ...... sejak"),
    ("Al-Amin - B", "Al-Amin - B"),
    ("a\r\n b  c\n\nd", "a\nb c\n\nd"),
    ("", ""), (None, ""),
]
# test_aturan: rapikan(asal) == harap untuk tiap kasus
# test_diulang_sama: rapikan(rapikan(asal)) == rapikan(asal) untuk tiap kasus
# test_baris_banyak_yang_rapi_tidak_berubah: rapikan("a\r\nb") == "a\nb"
```

- [ ] **Step 2: Jalankan, pastikan gagal.** `python -m unittest uji.uji_redaksi` → `ImportError` pada `redaksi`.

- [ ] **Step 3: Tulis `rapikan`.** Urutan langkahnya menentukan hasil, jadi dipakai persis begini (sudah dicoba stabil pada 200.000 teks acak):

```python
def _sela(m):
    kata = m.group(0)
    if re.search(r"\d", kata):          # nomor surat dan luas tidak disentuh
        return kata
    return re.sub(r"([,;])(?=[^\W\d_])", r"\1 ", kata)

def rapikan(teks):
    hasil = []
    for baris in re.sub(r"\r\n?", "\n", teks or "").split("\n"):
        baris = re.sub(r"\s+", " ", baris).strip()
        baris = re.sub(r"\S+", _sela, baris)
        baris = re.sub(r"\( +", "(", baris)
        baris = re.sub(r" +(?=\)|[,;:](?:\W|$)|\.(?:[\s);,]|$))", "", baris)
        hasil.append(baris)
    return "\n".join(hasil)
```

- [ ] **Step 4: Jalankan lagi.** Perintah yang sama → `OK`.

### Task 2: Rute

**Files:** Modify `berkas/rute/berkas.py` (sesudah `urai_riwayat`); Test `uji/uji_redaksi.py`

**Interfaces:**
- Consumes: `redaksi.rapikan`, `redaksi.BATAS_TEKS`
- Produces: `POST /berkas/redaksi/siapkan`, medan `isian` berulang → `{"isian": [{"nomor": 0, "rapi": "…"}, …]}`, satu entri per isian menurut urutan kiriman, termasuk yang kosong. Tahap 2 menambah kunci lain di jawaban ini.

- [ ] **Step 1: Tulis uji yang gagal**, kelas `UjiRute(DasarWeb)` (impor seperti `uji_riwayat_teks.py`):

```python
def test_urutan_dan_isian_kosong(self):
    j = self.klien(masuk=True).post("/berkas/redaksi/siapkan",
                                    data={"isian": ["a  b", "", "c ,d"]})
    self.assertEqual(j.status_code, 200)
    self.assertEqual(j.get_json()["isian"], [
        {"nomor": 0, "rapi": "a b"}, {"nomor": 1, "rapi": ""}, {"nomor": 2, "rapi": "c, d"}])
# test_perlu_masuk: klien tanpa masuk -> status 303
# test_terlalu_panjang: dua isian "x" * 10001 -> 413 dan ada kunci "galat"
# test_tanpa_token: self.app.test_client() biasa dengan kuki sesi yang sah tetapi
#   tanpa _csrf -> 400; ikuti cara uji CSRF yang sudah ada di uji_web.py
```

- [ ] **Step 2: Jalankan, pastikan gagal** dengan 404/405 pada rute baru.
- [ ] **Step 3: Tulis `siapkan_redaksi()`** memakai `request.form.getlist("isian")`. Pesan 413: `"Tulisannya terlalu panjang."`
- [ ] **Step 4: Jalankan** `python -m unittest uji.uji_redaksi` → `OK`.

### Task 3: Tombol dan pratinjau

**Files:** Modify `berkas/web.py`, `static/app.js`, `static/style.css`; Test `uji/uji_redaksi.py`

**Interfaces:**
- Consumes: rute Task 2; `escOcr`, `picuOcr` di `app.js`
- Produces: `web._kartu_redaksi(bagian: str, boleh_ubah: bool) -> str`, `bagian` = `"riwayat"` atau `"dokumen"`; atribut `data-redaksi`, `data-redaksi-periksa`, `data-redaksi-hasil`

- [ ] **Step 1: Tulis uji yang gagal:**

```python
def test_tombol_di_dua_tab(self):
    isi = self.klien(masuk=True).get("/berkas/baru").get_data(as_text=True)
    self.assertEqual(isi.count('data-redaksi="riwayat"'), 1)
    self.assertEqual(isi.count('data-redaksi="dokumen"'), 1)

def test_baca_saja_tanpa_tombol(self):
    self.assertEqual(web._kartu_redaksi("riwayat", False), "")
```

- [ ] **Step 2: Jalankan, pastikan gagal.**
- [ ] **Step 3: Tulis `_kartu_redaksi`** dan pasang di `halaman_form`: di `p_asal` sebelum kartu Riwayat perolehan, di `p_dok` sebelum kartu Dokumen baku. Judul «Rapikan spasi»; tombol `type="button"` «Rapikan spasi»; petunjuk: «Merapikan spasi ganda dan spasi di sekitar tanda baca. Ejaan, nama, dan angka tidak diubah. Hasilnya ditampilkan dulu untuk diperiksa.» Wadah hasil memakai `aria-live="polite"`.
- [ ] **Step 4: Tulis `pasangRedaksi()`** di `app.js`, dipanggil sesudah `pasangOcr()`:
  - Isian: riwayat `[name="riwayat_uraian"], [name="riwayat_bukti"]`; dokumen `textarea[name^="baku_"], [name="dokumen_uraian"]`, dicari di dalam `form`.
  - Kirim semua nilainya sebagai `isian` beserta `_csrf`; penanganan 401 dan galat sama dengan `urai` di `pasangOcr`. Tombol dimatikan selama menunggu.
  - Simpan pasangan elemen + nilai saat dikirim. Tampilkan hanya yang `rapi` berbeda dari nilai itu, dalam `table.ocr-pratinjau`: centang (bawaan tercentang), nomor, Lama, Baru. Semua teks lewat `escOcr`; spasi ganda, spasi tepi, dan spasi sebelum tanda baca di kolom Lama ditandai `<mark>`.
  - Tidak ada yang berubah → «Spasinya sudah rapi.»
  - Tombol «Terapkan yang dicentang» dan «Batal». Saat diterapkan, isian yang nilainya sudah berbeda dari saat dikirim atau elemennya tidak lagi di dalam `form` dilewati. Yang lain diisi, diberi kelas `tersinkron`, lalu dipicu `input` dan `change`.
  - Pesan akhir: «N isian dirapikan. Periksa isinya, lalu tekan **Simpan**.», ditambah «M isian dilewati karena berubah sejak diperiksa.» bila ada.
- [ ] **Step 5: Tambah gaya** `.redaksi-teks{white-space:pre-wrap}` untuk kolom Lama dan Baru.
- [ ] **Step 6: Jalankan** `python -m unittest uji.uji_redaksi` → `OK`.

### Task 4: Pemeriksaan akhir

- [ ] **Step 1: Uji lama tetap lulus.** Tidak saling bergantung (basis datanya folder sementara masing-masing), jadi dijalankan bersamaan:

```bash
python -m unittest uji.uji_redaksi uji.uji_riwayat_teks > "$TMP/a.txt" 2>&1 & A=$!
python -m unittest uji.uji_web > "$TMP/b.txt" 2>&1 & B=$!
wait $A; echo "a: $?"; wait $B; echo "b: $?"; tail -n 4 "$TMP/a.txt" "$TMP/b.txt"
```

  Harapan: keduanya `0` dan `OK`. Sebelum perubahan, `uji_web` + `uji_riwayat_teks` = 225 uji, lulus semua.
- [ ] **Step 2: Coba di peramban** dengan basis data sementara (`db.DIR_DATA`/`db.BERKAS_DB` dialihkan sebelum `db.siapkan()`), berkas fiktif, dan server dimulai ulang sesudah mengubah `static/`. Periksa:
  - dua baris riwayat, satu dengan spasi ganda → hanya satu yang tampil; diterapkan, disimpan, dimuat ulang → rapi;
  - slot baku dan dokumen tambahan ikut terbaca;
  - centang dilepas → isian itu tidak berubah;
  - isian diketik ulang, atau barisnya dihapus, saat pratinjau terbuka → dilewati dengan pesan;
  - teks dua baris yang sudah rapi → «Spasinya sudah rapi.»;
  - isian berisi `<b>x</b>  y` tampil sebagai teks, bukan huruf tebal.
- [ ] **Step 3: Jelaskan diff ke pemilik dalam 5 poin** (aturan `CLAUDE.md`), lalu tanyakan apakah boleh commit dan push ke `main`.
