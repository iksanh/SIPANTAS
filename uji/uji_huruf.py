"""Ubah huruf (app.js, Ctrl+Shift+U): fungsi pengubahnya dijalankan lewat node.

app.js tidak bergantung pada pustaka luar, jadi cukup dimuat dengan window/
document tiruan; fungsinya terbuka di window.SipantasHuruf.ubah(teks, jenis).
Dilewati bila node tidak terpasang.
"""
import json
import os
import shutil
import subprocess
import unittest

APP_JS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "static", "app.js")
NODE = shutil.which("node")

PEMUAT = r"""
var fs = require("fs");
global.window = {};
global.document = { addEventListener: function () {} };
eval(fs.readFileSync(process.argv[1], "utf8"));
var kasus = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(kasus.map(function (k) {
  return window.SipantasHuruf.ubah(k[0], k[1]);
})));
"""


@unittest.skipUnless(NODE, "node tidak terpasang")
class UbahHuruf(unittest.TestCase):
    def ubah(self, *kasus):
        h = subprocess.run([NODE, "-e", PEMUAT, APP_JS], input=json.dumps(kasus),
                           capture_output=True, text=True, encoding="utf-8", check=True)
        return json.loads(h.stdout)

    def test_kapital_tiap_kata(self):
        self.assertEqual(self.ubah(
            ("BUDI SANTOSO", "kata"),
            ("jl. a. yani no. 2a", "kata"),
            ("siti ma'rufah", "kata"),
            ("desa bumi-beringin (kec. luwuk)", "kata"),
        ), ["Budi Santoso", "Jl. A. Yani No. 2a", "Siti Ma'rufah",
            "Desa Bumi-Beringin (Kec. Luwuk)"])

    def test_huruf_besar_kecil_dan_balik(self):
        self.assertEqual(self.ubah(
            ("Kabupaten Banggai", "besar"),
            ("Kabupaten BANGGAI", "kecil"),
            ("Kabupaten BANGGAI", "balik"),
        ), ["KABUPATEN BANGGAI", "kabupaten banggai", "kABUPATEN banggai"])

    def test_kalimat_biasa(self):
        self.assertEqual(self.ubah(
            ("TANAH INI KOSONG. DIKUASAI SEJAK 1990!  BATAS JELAS?\nya", "kalimat"),
            ("  tanah kebun", "kalimat"),
        ), ["Tanah ini kosong. Dikuasai sejak 1990!  Batas jelas?\nYa", "  Tanah kebun"])

    def test_angka_dan_teks_kosong_tidak_berubah(self):
        self.assertEqual(self.ubah(("", "kata"), ("123/456", "besar")), ["", "123/456"])


if __name__ == "__main__":
    unittest.main()
