# -*- coding: utf-8 -*-
"""Uji koreksi dokumen oleh Koorsub (berkas/koreksi.py, rute web, dan API HP).

    python -m unittest uji.uji_koreksi
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, izin, koreksi                                  # noqa: E402
from berkas.dokumen import terbitkan                                  # noqa: E402
from uji import uji_web                                               # noqa: E402

PDF = b"%PDF-1.4 uji"


def _rakit_palsu(gagal=None):
    """Pengganti terbitkan.rakit: menulis docx kosong ke `tujuan`."""
    def rakit(k, berkas_id, jenis, tujuan=None):
        if jenis == gagal:
            raise ValueError(f"{jenis} gagal dirakit")
        with open(tujuan, "wb") as fh:
            fh.write(b"docx")
        return tujuan, {}, {}
    return rakit


class DasarKoreksi(uji_web.Dasar):
    petugas = uji_web.Rbac.petugas
    buat_berkas = uji_web.Rbac.buat_berkas
    berkas_yatim = uji_web.Rbac.berkas_yatim

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._dir_asli = koreksi.DIR_KOREKSI
        koreksi.DIR_KOREKSI = tempfile.mkdtemp(prefix="uji-koreksi-")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(koreksi.DIR_KOREKSI, ignore_errors=True)
        koreksi.DIR_KOREKSI = cls._dir_asli
        super().tearDownClass()

    def setUp(self):
        self._tambal = [mock.patch.object(koreksi, "_ke_pdf", return_value=PDF),
                        mock.patch.object(terbitkan, "rakit", side_effect=_rakit_palsu())]
        for t in self._tambal:
            t.start()

    def tearDown(self):
        for t in self._tambal:
            t.stop()

    def sql(self, kueri, *isi):
        k = db.sambung()
        try:
            r = k.execute(kueri, isi)
            hasil = r.fetchall() if kueri.lstrip().upper().startswith("SELECT") else None
            k.commit()
            return hasil
        finally:
            k.close()

    def satu(self, kueri, *isi):
        return self.sql(kueri, *isi)[0][0]

    def berkas(self):
        return self.buat_berkas(self.klien(masuk=True))

    def putaran(self, bid):
        k = db.sambung()
        try:
            return koreksi.buat_putaran(k, bid, None)
        finally:
            k.close()

    def jawab(self, kid, hasil="setuju", komentar="", isi=None):
        k = db.sambung()
        try:
            return koreksi.jawab(k, kid, None, hasil, komentar, isi)
        finally:
            k.close()


class UjiModul(DasarKoreksi):
    def test_peran_koorsub_dikenal(self):
        self.assertIn("koorsub", izin.NAMA_PERAN)
        self.assertEqual(izin.NAMA_PERAN["koorsub"], "Koorsub")
        self.assertIn(("koorsub", "Koorsub"), izin.PILIHAN_PERAN)
        self.assertTrue(izin.koorsub({"peran": "koorsub"}))
        self.assertTrue(izin.koorsub({"peran": "admin"}))
        self.assertFalse(izin.koorsub({"peran": "petugas"}))

    def test_putaran_dikabulkan_tiga_dokumen(self):
        bid = self.berkas()
        terbit = self.satu("SELECT COUNT(*) FROM dokumen_terbit")
        baris = self.putaran(bid)
        self.assertEqual([b["jenis"] for b in baris], ["bap", "risalah", "sk"])
        self.assertEqual({b["putaran"] for b in baris}, {1})
        self.assertEqual({b["status"] for b in baris}, {"menunggu"})
        for b in baris:
            with open(koreksi.jalur(b["file_pdf"]), "rb") as fh:
                self.assertEqual(fh.read(), PDF)
        self.assertEqual(self.satu("SELECT status FROM berkas WHERE id=?", bid), "diperiksa")
        self.assertEqual(self.satu("SELECT COUNT(*) FROM dokumen_terbit"), terbit)

    def test_putaran_ditolak_tanpa_sk(self):
        bid = self.berkas()
        self.sql("UPDATE risalah SET kesimpulan='ditolak' WHERE berkas_id=?", bid)
        self.assertEqual([b["jenis"] for b in self.putaran(bid)], ["bap", "risalah"])

    def test_putaran_kedua_membatalkan_yang_menunggu(self):
        bid = self.berkas()
        lama = self.putaran(bid)
        baru = self.putaran(bid)
        self.assertEqual({b["putaran"] for b in baru}, {2})
        for b in lama:
            self.assertEqual(self.satu("SELECT status FROM koreksi WHERE id=?", b["id"]), "batal")

    def test_gagal_rakit_tidak_menulis_apa_pun(self):
        bid = self.berkas()
        lama = self.putaran(bid)
        jumlah, isi_folder = self.satu("SELECT COUNT(*) FROM koreksi"), sorted(os.listdir(koreksi.DIR_KOREKSI))
        with mock.patch.object(terbitkan, "rakit", side_effect=_rakit_palsu(gagal="risalah")):
            with self.assertRaises(ValueError):
                self.putaran(bid)
        self.assertEqual(self.satu("SELECT COUNT(*) FROM koreksi"), jumlah)
        self.assertEqual(sorted(os.listdir(koreksi.DIR_KOREKSI)), isi_folder)
        for b in lama:
            self.assertEqual(self.satu("SELECT status FROM koreksi WHERE id=?", b["id"]), "menunggu")

    def test_menunggu_hanya_status_menunggu(self):
        bid = self.berkas()
        b = self.putaran(bid)
        self.jawab(b[0]["id"])
        k = db.sambung()
        try:
            ids = [r["id"] for r in koreksi.menunggu(k) if r["berkas_id"] == bid]
            r = [r for r in koreksi.menunggu(k) if r["berkas_id"] == bid][0]
        finally:
            k.close()
        self.assertEqual(ids, [b[1]["id"], b[2]["id"]])
        self.assertEqual(r["nama_pemohon"], "Uji Penerima")
        self.assertEqual(r["jenis"], "risalah")

    def test_jawab_setuju(self):
        b = self.putaran(self.berkas())[0]
        r = self.jawab(b["id"], "setuju", "Sudah benar")
        self.assertEqual((r["status"], r["komentar"], r["file_koreksi"]), ("setuju", "Sudah benar", None))
        self.assertTrue(r["diperiksa_pada"])

    def test_jawab_perbaikan_wajib_pdf(self):
        b = self.putaran(self.berkas())[0]
        with self.assertRaisesRegex(ValueError, "permintaan_salah"):
            self.jawab(b["id"], "perbaikan", "typo nama")
        r = self.jawab(b["id"], "perbaikan", "typo nama", PDF + b" coretan")
        self.assertEqual(r["status"], "perbaikan")
        with open(koreksi.jalur(r["file_koreksi"]), "rb") as fh:
            self.assertEqual(fh.read(), PDF + b" coretan")

    def test_jawab_ulang_sama_aman(self):
        b = self.putaran(self.berkas())[0]
        r1 = self.jawab(b["id"], "perbaikan", "a", PDF + b"1")
        r2 = self.jawab(b["id"], "perbaikan", "a", PDF + b"1")
        self.assertEqual(r1["file_koreksi"], r2["file_koreksi"])
        self.assertEqual(r1["diperiksa_pada"], r2["diperiksa_pada"])

    def test_jawab_beda_ditolak(self):
        b = self.putaran(self.berkas())[0]
        self.jawab(b["id"], "setuju")
        with self.assertRaisesRegex(ValueError, "sudah_diperiksa"):
            self.jawab(b["id"], "perbaikan", "", PDF)

    def test_jawab_yang_batal_ditolak(self):
        bid = self.berkas()
        lama = self.putaran(bid)
        self.putaran(bid)
        with self.assertRaisesRegex(ValueError, "dibatalkan"):
            self.jawab(lama[0]["id"])

    def test_komentar_terlalu_panjang(self):
        b = self.putaran(self.berkas())[0]
        with self.assertRaisesRegex(ValueError, "permintaan_salah"):
            self.jawab(b["id"], "setuju", "x" * 2001)

    def test_hasil_tak_dikenal(self):
        b = self.putaran(self.berkas())[0]
        with self.assertRaisesRegex(ValueError, "permintaan_salah"):
            self.jawab(b["id"], "batal")

    def test_pdf_bukan_pdf(self):
        b = self.putaran(self.berkas())[0]
        with self.assertRaisesRegex(ValueError, "pdf_rusak"):
            self.jawab(b["id"], "perbaikan", "", b"bukan pdf")


class UjiWeb(DasarKoreksi):
    def test_tombol_siap_koreksi_membuat_putaran(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn('form="form-koreksi"', h)
        self.assertIn(f'<form id="form-koreksi" method="post" action="/berkas/{bid}/siap-koreksi">', h)
        j = a.post(f"/berkas/{bid}/siap-koreksi")
        self.assertEqual(j.status_code, 303)
        self.assertIn("pesan=koreksi_dikirim", j.headers["Location"])
        self.assertEqual(self.satu("SELECT COUNT(*) FROM koreksi WHERE berkas_id=?", bid), 3)

    def test_gagal_rakit_ditampilkan(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        with mock.patch.object(terbitkan, "rakit", side_effect=_rakit_palsu(gagal="bap")):
            j = a.post(f"/berkas/{bid}/siap-koreksi")
        self.assertEqual(j.status_code, 303)
        self.assertIn("galat=", j.headers["Location"])
        self.assertEqual(self.satu("SELECT COUNT(*) FROM koreksi WHERE berkas_id=?", bid), 0)

    def test_petugas_lain_ditolak(self):
        pa, pb = self.petugas("koreksi_a"), self.petugas("koreksi_b")
        bid = self.buat_berkas(pa)
        # Penangan 403 aplikasi mengalihkan POST kembali (303); yang dijaga: tidak ada putaran.
        self.assertNotEqual(pb.post(f"/berkas/{bid}/siap-koreksi").status_code, 200)
        self.assertEqual(self.satu("SELECT COUNT(*) FROM koreksi WHERE berkas_id=?", bid), 0)
        kid = self.putaran(bid)[0]["id"]
        self.assertEqual(pb.get(f"/koreksi/{kid}/asli").status_code, 403)
        self.assertEqual(pa.get(f"/koreksi/{kid}/asli").status_code, 200)

    def test_kartu_menampilkan_riwayat(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        b = self.putaran(bid)
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn("Koreksi Koorsub", h)
        self.assertIn("Menunggu", h)
        self.assertIn(f'/koreksi/{b[0]["id"]}/asli', h)
        self.jawab(b[0]["id"], "perbaikan", "Nama pemohon <salah> ketik", PDF + b" coretan")
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn("Perlu perbaikan", h)
        self.assertIn("Nama pemohon &lt;salah&gt; ketik", h)
        self.assertIn(f'/koreksi/{b[0]["id"]}/koreksi', h)

    def test_unduh_pdf(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        kid = self.putaran(bid)[0]["id"]
        j = a.get(f"/koreksi/{kid}/asli")
        self.assertEqual((j.status_code, j.mimetype, j.data), (200, "application/pdf", PDF))
        self.assertIn("no-store", j.headers["Cache-Control"])
        self.assertEqual(a.get(f"/koreksi/{kid}/koreksi").status_code, 404)   # belum dikoreksi
        self.assertEqual(a.get(f"/koreksi/{kid}/lain").status_code, 404)

    def test_baca_saja_tanpa_tombol(self):
        bid = self.berkas_yatim()
        j = self.petugas("koreksi_baca").get(f"/berkas/{bid}")
        self.assertEqual(j.status_code, 200)
        self.assertNotIn('form="form-koreksi"', j.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
