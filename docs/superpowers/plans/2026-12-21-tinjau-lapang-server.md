# Tinjau lapang — sisi server — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use `- [ ]`.

**Goal:** Tanda berkas tinjau lapang (manual + otomatis dari Surat Tugas/BAP), API daftar untuk HP, dan foto dari petugas mana pun diterima untuk berkas bertanda.
**Spec:** `D:\DEV\sipantas-mobile\docs\superpowers\specs\2026-12-21-tinjau-lapang-design.md`

## Global Constraints
- Kolom `berkas.tinjau_lapang INTEGER NOT NULL DEFAULT 0`; ada di SKEMA dan `migrasi()`.
- Formulir tanpa medan `tinjau_lapang` tidak mengubah nilainya.
- `GET /api/hp/tinjau` → `{"berkas":[{id, nomor_berkas, nib, desa, desa_jenis, kecamatan, pemohon, foto_masuk, pemotret:[{nama,jumlah,terakhir}]}], "minimal": 4}`; 401 `token_tidak_berlaku`.
- Uji: `python -m unittest discover -s uji -t . -p "uji_*.py"`; `uji_dokumen`/`uji_konteks` diabaikan.

## Review Focus
1. Formulir lain (SK kolektif, salin) menyimpan berkas tanpa medan centang → tanda tidak hilang (uji T1).
2. Petugas B mengirim foto untuk berkas bertanda milik A → terhubung ke berkas A; berkas tidak bertanda milik A → tidak terhubung (uji T2).
3. Berkas yatim bertanda tampil untuk semua petugas di API (uji T2).
4. Mencetak BAP mencabut tanda; Surat Tugas memasang (uji T1).
5. Pemotret yang sudah dihapus/akun nonaktif tetap terhitung tanpa crash (LEFT JOIN) (uji T2).

### Task 1: Kolom, centang web, otomatis dari cetak
Files: `berkas/db.py`, `berkas/formulir.py`, `berkas/web.py`, `berkas/dokumen/terbitkan.py`; uji `uji/uji_tinjau.py`.
- [ ] Tests: `test_centang_disimpan_dan_dicabut`, `test_formulir_tanpa_medan_tidak_mengubah`, `test_surat_tugas_memasang_bap_mencabut` (rakit dipalsukan), `test_kolom_ada_setelah_migrasi`.
- [ ] RED → implement → GREEN (`uji_tinjau uji_web`) → commit.

### Task 2: API daftar dan penerimaan foto tim
Files: `berkas/foto_hp.py` (`daftar_tinjau(k)`, `simpan`/`cocokkan` menerima berkas bertanda), `berkas/rute/hp.py`; uji `uji/uji_tinjau.py`.
- [ ] Tests: `test_api_daftar_tinjau` (bentuk JSON, pemohon, NIB, desa), `test_api_tanpa_token_401`, `test_foto_tim_masuk_ke_berkas_bertanda`, `test_foto_berkas_tak_bertanda_milik_orang_lain_tidak_terhubung`, `test_hitungan_pemotret`, `test_berkas_yatim_bertanda_terlihat`.
- [ ] RED → implement → GREEN (`uji_tinjau uji_foto_hp uji_hp`) → commit.

### Task 3: Penutup
- [ ] Seluruh uji; tidak ada kegagalan baru.
