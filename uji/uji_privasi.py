# -*- coding: utf-8 -*-
"""Uji halaman kebijakan privasi: harus terbuka untuk umum, karena alamatnya
didaftarkan di Google Cloud Console dan dibuka orang yang tidak punya akun."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uji import uji_web                                              # noqa: E402


class Privasi(uji_web.Dasar):
    def isi(self, klien=None):
        j = (klien or self.klien()).get("/privasi")
        self.assertEqual(j.status_code, 200)
        return j.get_data(as_text=True)

    def test_terbuka_tanpa_masuk(self):
        isi = self.isi()
        self.assertIn("Kebijakan Privasi", isi)
        self.assertIn("Google Drive", isi)

    def test_terbuka_juga_sesudah_masuk(self):
        self.assertIn("Kebijakan Privasi", self.isi(self.klien(masuk=True)))

    def test_email_kontak_bisa_diganti_lewat_setelan(self):
        with mock.patch.dict(os.environ, {"EMAIL_KONTAK": "kantor@contoh.go.id"}):
            self.assertIn("mailto:kantor@contoh.go.id", self.isi())

    def test_email_kontak_kosong_memakai_bawaan(self):
        with mock.patch.dict(os.environ, {"EMAIL_KONTAK": " "}):
            self.assertRegex(self.isi(), r"mailto:[^\"@]+@[^\"]+")

    def test_email_kontak_diamankan(self):
        with mock.patch.dict(os.environ, {"EMAIL_KONTAK": '"><script>x</script>'}):
            self.assertNotIn("<script>x", self.isi())

    def test_ditautkan_dari_halaman_masuk(self):
        self.assertIn('href="/privasi"', self.klien().get("/masuk").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
