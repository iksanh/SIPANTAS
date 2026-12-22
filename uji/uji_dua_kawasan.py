# -*- coding: utf-8 -*-
"""Satu bidang tanah di dua Kawasan RTRW (isian rtrw_2 dan kesesuaian_2).

Redaksinya mengikuti contoh Berita Acara Kantah: «… berada dalam A dan B, sehingga
bidang tanah tersebut “Sesuai Bersyarat” dan “Sesuai” berdasarkan Peraturan
Daerah …». Kata «berdasarkan» berlaku juga untuk satu kawasan.

    python -m unittest uji.uji_dua_kawasan
"""
import re
import unittest

from berkas import db
from berkas.dokumen import docxgen, konteks, sk_kolektif, terbitkan

from . import uji_hp_badan_hukum as hpbh

KAWASAN_1 = "Kawasan Permukiman Perkotaan"
KAWASAN_2 = "Kawasan Pertambangan Mineral Logam"
KEDUANYA = f"berada dalam {KAWASAN_1} dan {KAWASAN_2}"
BEDA = "“Sesuai Bersyarat” dan “Sesuai”"
DUA = {"rtrw": KAWASAN_1, "kesesuaian": "Sesuai Bersyarat",
       "rtrw_2": KAWASAN_2, "kesesuaian_2": "Sesuai"}


class DuaKawasan(hpbh.HpBadanHukum):
    """Memakai penyiapan berkas uji HPBH; ujinya sendiri tidak diulang."""

    def _pakai_varian(self, varian):
        asli = terbitkan._varian
        terbitkan._varian = lambda k, d: varian
        self.addCleanup(setattr, terbitkan, "_varian", asli)

    def _rapi(self, bid, jenis):
        return re.sub(r"\s+", " ", self._teks(bid, jenis))

    def test_tersimpan_dan_tampil_lagi(self):
        c, bid = self._berkas(**DUA)
        t = self._muat(bid)["tanah"]
        self.assertEqual({kol: t[kol] for kol in DUA}, DUA)
        for alamat in ("/berkas/baru", f"/berkas/{bid}"):
            halaman = c.get(alamat).get_data(as_text=True)
            for nama in ("rtrw_2", "kesesuaian_2"):
                self.assertEqual(halaman.count(f'name="{nama}"'), 1, (alamat, nama))
        self.assertIn(f'value="{KAWASAN_2}"', halaman)

    def test_kiriman_tanpa_medannya_tidak_menghapus(self):
        c, bid = self._berkas(**DUA)
        c.post(f"/berkas/{bid}", data=self._form())
        self.assertEqual(self._muat(bid)["tanah"]["rtrw_2"], KAWASAN_2)
        c.post(f"/berkas/{bid}", data=self._form(rtrw_2="", kesesuaian_2=""))
        self.assertIsNone(self._muat(bid)["tanah"]["rtrw_2"])

    def test_redaksi_di_ketiga_dokumen(self):
        _, bid = self._berkas(**DUA)
        for jenis in ("bap", "risalah", "sk"):
            teks = self._rapi(bid, jenis)
            self.assertIn(KEDUANYA, teks, jenis)
            self.assertIn(f"tersebut {BEDA} berdasarkan Peraturan Daerah", teks, jenis)
            self.assertNotIn(f"{BEDA} dengan", teks, jenis)

    def test_redaksi_di_semua_tata_naskah(self):
        _, bid = self._berkas(**DUA)
        for varian in ("", "wakaf", "hp", "hgbbh"):
            self._pakai_varian(varian)
            for jenis in ("bap", "risalah", "sk"):
                teks = self._rapi(bid, jenis)
                if (varian, jenis) == ("wakaf", "sk"):       # tidak memuat kesesuaian
                    self.assertNotIn(BEDA, teks)
                    continue
                self.assertIn(f"{BEDA} berdasarkan Peraturan Daerah", teks, (varian, jenis))
                self.assertNotIn(f"{BEDA} dengan", teks, (varian, jenis))
                # risalah baku & wakaf menulis «sesuai {{kesesuaian}}» di satu paragraf
                self.assertNotIn(f"sesuai {BEDA}", teks, (varian, jenis))

    def test_kesesuaian_sama_ditulis_sekali(self):
        _, bid = self._berkas(**dict(DUA, kesesuaian="Sesuai"))
        bap = self._rapi(bid, "bap")
        self.assertIn(KEDUANYA, bap)
        self.assertIn("tersebut Sesuai berdasarkan Peraturan Daerah", bap)

    def test_satu_kawasan(self):
        _, bid = self._berkas(rtrw_2="", kesesuaian_2="")
        for jenis in ("bap", "risalah", "sk"):
            teks = self._rapi(bid, jenis)
            self.assertIn("berada dalam Kawasan Perdagangan dan Jasa, sehingga bidang tanah "
                          "tersebut Sesuai berdasarkan Peraturan Daerah", teks, jenis)
            self.assertNotIn("Sesuai dengan Peraturan Daerah", teks, jenis)

    def test_sk_kolektif_memuat_kedua_kawasan(self):
        _, bid = self._berkas(**DUA)
        k = db.sambung()
        try:
            baris = sk_kolektif._baris(*konteks.bangun(k, bid))
        finally:
            k.close()
        self.assertEqual(baris["rtrw"], f"{KAWASAN_1} dan {KAWASAN_2}")

    def test_isian_setengah_diperingatkan(self):
        for lain, potongan in (({"kesesuaian_2": ""}, "Kesesuaian kawasan kedua"),
                               ({"rtrw_2": ""}, "Kawasan RTRW kedua"),
                               ({"kesesuaian": ""}, "Kesesuaian kawasan pertama")):
            _, bid = self._berkas(**dict(DUA, **lain))
            pesan = " ".join(p for t, p in self._periksa(bid) if t == "peringatan")
            self.assertIn(potongan, pesan)
        _, bid = self._berkas(**DUA)
        self.assertNotIn("kawasan", " ".join(p for _, p in self._periksa(bid)).lower())

    def test_pola_terpecah_di_beberapa_run(self):
        """Word suka memecah penanda; gaya huruf di sekitarnya harus tetap."""
        p = docxgen.Document().add_paragraph()
        for potongan in ("tersebut se", "suai {{kese", "suaian}} de", "ngan Peraturan Daerah"):
            p.add_run(potongan)
        p.runs[3].bold = True
        docxgen._ganti_pola(p, konteks.POLA_DUA_KESESUAIAN)
        self.assertEqual(p.text, "tersebut {{kesesuaian}} berdasarkan Peraturan Daerah")
        self.assertTrue(p.runs[3].bold)


# uji warisan sudah dijalankan modulnya sendiri
for _nama in [n for n in dir(hpbh.HpBadanHukum) if n.startswith("test_")]:
    if _nama not in DuaKawasan.__dict__:
        setattr(DuaKawasan, _nama, None)


if __name__ == "__main__":
    unittest.main()
