# -*- coding: utf-8 -*-
"""Uji perapian spasi (berkas/redaksi.py), rutenya, dan tombolnya.

    python -m unittest uji.uji_redaksi

Semua contohnya karangan.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import redaksi, web                                       # noqa: E402
from uji.uji_web import Dasar as DasarWeb                             # noqa: E402

KASUS = [
    ("Tanah  di beli oleh A ", "Tanah di beli oleh A"),   # ejaan bukan urusan perapian
    ("Tanah\u00a0\tmilik A", "Tanah milik A"),
    ("a ,b ;c", "a, b; c"),
    ("dibeli A,lalu dijual", "dibeli A, lalu dijual"),
    ("( alm )", "(alm)"),
    ("Nama : Ahmad", "Nama: Ahmad"),
    ("luas 1.289 m² , AJB No. 12/2005 .", "luas 1.289 m², AJB No. 12/2005."),
    ("harga 1,5 ,tanggal", "harga 1,5, tanggal"),
    ("A/12,B", "A/12,B"),
    ("oleh ...... sejak", "oleh ...... sejak"),
    ("dijual oleh . . . . sejak 1990", "dijual oleh . . . . sejak 1990"),
    ("AJB Nomor . . . . / 2005 tanggal . . .", "AJB Nomor . . . . / 2005 tanggal . . ."),
    ("oleh ...... . Lalu", "oleh ...... . Lalu"),
    ("Al-Amin - B", "Al-Amin - B"),
    ("a\r\n b  c\n\nd", "a\nb c\n\nd"),
    ("", ""),
    (None, ""),
]


class UjiRapikan(unittest.TestCase):
    def test_aturan(self):
        for asal, harap in KASUS:
            with self.subTest(asal=asal):
                self.assertEqual(redaksi.rapikan(asal), harap)

    def test_diulang_sama(self):
        for asal, _ in KASUS:
            with self.subTest(asal=asal):
                sekali = redaksi.rapikan(asal)
                self.assertEqual(redaksi.rapikan(sekali), sekali)

    def test_baris_banyak_yang_rapi_tidak_berubah(self):
        # peramban mengirim ganti baris sebagai \r\n, sedangkan textarea.value \n
        self.assertEqual(redaksi.rapikan("a\r\nb"), "a\nb")


class UjiRute(DasarWeb):
    ALAMAT = "/berkas/redaksi/siapkan"

    def test_urutan_dan_isian_kosong(self):
        j = self.klien(masuk=True).post(self.ALAMAT, data={"isian": ["a  b", "", "c ,d"]})
        self.assertEqual(j.status_code, 200)
        self.assertEqual(j.get_json()["isian"], [
            {"nomor": 0, "rapi": "a b"}, {"nomor": 1, "rapi": ""},
            {"nomor": 2, "rapi": "c, d"}])

    def test_perlu_masuk(self):
        j = self.klien().post(self.ALAMAT, data={"isian": ["a  b"]})
        self.assertEqual(j.status_code, 303)

    def test_terlalu_panjang(self):
        j = self.klien(masuk=True).post(self.ALAMAT, data={"isian": ["x" * 10001] * 2})
        self.assertEqual(j.status_code, 413)
        self.assertIn("galat", j.get_json())

    def test_tanpa_token(self):
        j = self.klien(masuk=True).post(self.ALAMAT, data={"isian": ["a  b"], "_csrf": ""})
        self.assertEqual(j.status_code, 400)

    def test_tombol_di_dua_tab(self):
        isi = self.klien(masuk=True).get("/berkas/baru").get_data(as_text=True)
        self.assertEqual(isi.count('data-redaksi="riwayat"'), 1)
        self.assertEqual(isi.count('data-redaksi="dokumen"'), 1)

    def test_baca_saja_tanpa_tombol(self):
        self.assertEqual(web._kartu_redaksi("riwayat", False), "")


if __name__ == "__main__":
    unittest.main()
