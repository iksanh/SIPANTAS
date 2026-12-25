# -*- coding: utf-8 -*-
"""Uji penyamaran data sebelum dikirim ke AI (berkas/samaran.py), rute, dan tombolnya.

    python -m unittest uji.uji_samaran

Semua nama dan nomornya karangan. Tidak ada permintaan ke internet.
"""
import os
import random
import re
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, jalur, samaran, web                                 # noqa: E402
from berkas.kata_umum import KATA_UMUM                                # noqa: E402
from uji.uji_web import Dasar as DasarWeb                             # noqa: E402

NAMA = ["Budi Santoso", "Tanah Milik"]
KASUS = [
    ("Tanah di beli oleh Budi Santoso dari Siti Aminah berdasarkan AJB No. 12/2005 "
     "tgl 3 Mei 2005",
     "Tanah di beli oleh [NAMA_1] dari [NAMA_2] [NAMA_3] berdasarkan AJB No. [ANGKA_1] "
     "tgl [TANGGAL_1]"),
    ("dijual budi kepada BUDI  SANTOSO (alm)", "dijual [NAMA_1] kepada [NAMA_2] (alm)"),
    ("an.budi dan budi-siti", "[NAMA_1] dan [NAMA_2]"),
    ("seluas 1.289 m² (seribu dua ratus delapan puluh sembilan meter persegi)",
     "seluas [ANGKA_1]"),
    ("NIK 7501010101010001, No.593/AJB/XII/2005.", "NIK [ANGKA_1], [ANGKA_2]."),
    ("tanggal 03-05-2005 dan 12 Pebruari 1990", "tanggal [TANGGAL_1] dan [TANGGAL_2]"),
    ("TANAH DIKUASAI HASAN SAMAN", "TANAH DIKUASAI [NAMA_1] [NAMA_2]"),
    ("lihat [NAMA_1] di surat", "lihat [ANGKA_1] di surat"),
    ("Desa Tanah Milik, tanah kering", "Desa [NAMA_1], tanah kering"),
]
NAMA_LAZIM = """Ahmad Siti Budi Hasan Rahmat Yusuf Sri Dewi Wati Aminah Abdul Fatma Ratna Agus
Rizal Adam Husain Ibrahim Ismail Umar Usman Ali Zainal Hamid Karim Salma Nur Indah Mulyadi
Suparman Hadi Joko Bambang Kartini Lestari Maryam Musa Idris Yunus Haris""".split()
KALIMAT = [
    "Bahwa bidang tanah yang dimohon sebelumnya dikuasai oleh orang tua pemohon secara turun temurun",
    "Kemudian tanah tersebut dijual kepada pemohon berdasarkan kwitansi pembayaran",
    "Tanah diperoleh dari warisan dan dibagi kepada para ahli waris menurut kesepakatan bersama",
    "Fotokopi Kartu Tanda Penduduk pemohon yang telah dilegalisir",
    "Surat Pernyataan Penguasaan Fisik Bidang Tanah yang diketahui oleh Kepala Desa dan dua orang saksi",
    "Akta Jual Beli yang dibuat di hadapan Camat selaku Pejabat Pembuat Akta Tanah",
    "Surat Keterangan Ahli Waris yang ditandatangani oleh Lurah dan dikuatkan oleh Camat",
    "Tanah dihibahkan oleh almarhum kepada anak kandungnya dan sampai sekarang dikuasai secara terus menerus",
    "Bukti pembayaran Pajak Bumi dan Bangunan tahun terakhir atas nama pemohon",
    "Sebagian tanah dipergunakan untuk rumah tinggal dan sebagian lagi untuk kebun, tidak dalam sengketa",
]


def samar(teks, **kw):
    bagian, peta = samaran.samarkan([teks], **kw)
    return samaran.gabung(bagian[0]), peta, bagian[0]


class UjiSamarkan(unittest.TestCase):
    def test_kasus(self):
        for asal, harap in KASUS:
            with self.subTest(asal=asal):
                hasil, peta, _ = samar(asal, nama=NAMA)
                self.assertEqual(hasil, harap)
                self.assertEqual(samaran.kembalikan(hasil, peta), asal)

    def test_nilai_sama_kode_sama(self):
        b, _ = samaran.samarkan(["oleh Rahmat", "dari Rahmat dan RAHMAT"])
        self.assertEqual([samaran.gabung(x) for x in b],
                         ["oleh [NAMA_1]", "dari [NAMA_1] dan [NAMA_2]"])

    def test_alamat_hanya_kata_khusus(self):
        self.assertEqual(samar("jalan ke mawar", lain=["Jalan Mawar"])[0], "jalan ke [NAMA_1]")

    def test_huruf_kecil_tak_dikenal_ditandai(self):
        self.assertIn({"teks": "ahmad", "asing": True}, samar("oleh ahmad")[2])

    def test_tutup(self):
        self.assertEqual(samar("oleh ahmad", tutup=["ahmad"])[2][-1],
                         {"kode": "[NAMA_1]", "asli": "ahmad", "kunci": False})

    def test_buka(self):
        hasil, _, bagian = samar("Kwitasni asli", buka=["kwitasni"])
        self.assertEqual(hasil, "Kwitasni asli")
        self.assertIn({"teks": "Kwitasni", "asing": True}, bagian)

    def test_buka_tidak_menembus_kunci(self):
        asal, harap = KASUS[0]
        self.assertEqual(samar(asal, nama=NAMA, buka=["budi", "budi santoso", "12/2005"])[0],
                         harap)

    def test_buka_kata_yang_ikut_tertutup(self):
        # "ahmad" ditutup, lalu petugas membuka "kwitansi-ahmad" yang ikut tertutup
        self.assertEqual(samar("ahmad kwitansi-ahmad", tutup=["ahmad"],
                               buka=["kwitansi-ahmad"])[0], "[NAMA_1] kwitansi-ahmad")

    def test_tanggal_dan_jumlah_berhuruf(self):
        for asal, harap in [
            ("tanggal tiga bulan Mei tahun dua ribu lima",
             "tanggal [TANGGAL_1] tahun [ANGKA_1]"),
            ("lahir lima Mei seribu sembilan ratus tujuh puluh", "lahir [TANGGAL_1] [ANGKA_1]"),
            ("Rp 25.000.000,- (dua puluh lima juta rupiah)",
             "Rp [ANGKA_1] ([ANGKA_2] rupiah)"),
            ("500 meter persegi (lima ratus meter persegi)",
             "[ANGKA_1] meter persegi ([ANGKA_2] meter persegi)"),
            ("sejak 3 - Mei - 2005", "sejak [TANGGAL_1]"),
            ("sejak bulan Mei 2005", "sejak bulan [TANGGAL_1]"),
            ("pada 3 Mei", "pada [TANGGAL_1]"),
            ("dua orang saksi atas satu bidang tanah", "dua orang saksi atas satu bidang tanah"),
        ]:
            with self.subTest(asal=asal):
                hasil, peta, _ = samar(asal)
                self.assertEqual(hasil, harap)
                self.assertEqual(samaran.kembalikan(hasil, peta), asal)

    def test_nama_yang_juga_kata_umum(self):
        # ada di formulir: terkunci; tidak ada: ditandai supaya petugas menutupnya
        self.assertEqual(samar("dibeli oleh Juli dari Cucu", nama=["Juli Astuti", "Cucu S"])[0],
                         "dibeli oleh [NAMA_1] dari [NAMA_2]")
        asing = [b["teks"] for b in samar("dibeli Juli Astuti dan cucu")[2] if b.get("asing")]
        self.assertEqual(asing, ["Juli", "cucu"])
        self.assertFalse(any(b.get("asing") for b in samar("sejak bulan Juli")[2]))

    def test_alamat_dari_kata_umum(self):
        lain = ["Kampung Baru RT 03, Lorong Masjid", "Sungai Besar", "Jalan"]
        self.assertEqual(samar("di Kampung Baru Lorong Masjid, sungai besar, jalan desa",
                               lain=lain)[0], "di [NAMA_1] [NAMA_2], [NAMA_3], jalan desa")

    def test_nama_menempel_ke_kata_lain(self):
        for asal, harap in [("an.Tanah Milik", "an.[NAMA_1]"), ("di-Tanah Milik", "di-[NAMA_1]"),
                            ("oleh Tanah-Milik", "oleh [NAMA_1]"),
                            ("12/Tanah Milik/2005", "[ANGKA_1][NAMA_1][ANGKA_2]")]:
            with self.subTest(asal=asal):
                self.assertEqual(samar(asal, nama=NAMA)[0], harap)

    def test_teks_panjang_tetap_cepat(self):
        for pola in ("....", "a_a_", "/a/a", "a''a''", "satu ", "mei ", "1 (satu "):
            with self.subTest(pola=pola):
                awal = time.perf_counter()
                samar((pola * 5000)[:20000], nama=NAMA)
                self.assertLess(time.perf_counter() - awal, 1.5)

    def test_acak(self):
        random.seed(4)
        potongan = ["Budi", "budi", "Santoso", " ", "12", "/", "(", "satu", ")", "[NAMA_1]",
                    "[", ".", ",", "Mei", "2005", "x", "-", "\n"]
        for _ in range(20000):
            asal = "".join(random.choice(potongan) for _ in range(10))
            hasil, peta, _ = samar(asal, nama=["Budi Santoso"])
            self.assertEqual(samaran.kembalikan(hasil, peta), asal)
            sisa = re.sub(samaran.KODE, "", hasil)
            self.assertNotRegex(sisa, r"\d", asal)
            self.assertNotRegex(sisa, r"(?i)(?<![^\W_])budi(?![^\W_])", asal)

    def test_kata_umum_bukan_nama(self):
        self.assertEqual([n for n in NAMA_LAZIM if n.lower() in KATA_UMUM], [])

    def test_kalimat_lazim_tidak_ramai(self):
        for asal in KALIMAT:
            with self.subTest(asal=asal):
                hasil, _, bagian = samar(asal)
                self.assertEqual(hasil, asal)
                self.assertEqual([b["teks"] for b in bagian if b.get("asing")], [])


class UjiRute(DasarWeb):
    ALAMAT = "/berkas/redaksi/siapkan"

    def kirim(self, **data):
        return self.klien(masuk=True).post(self.ALAMAT, data=data)

    def test_tanpa_samar_seperti_tahap_1(self):
        self.assertEqual(self.kirim(isian=["a  b"]).get_json(),
                         {"isian": [{"nomor": 0, "rapi": "a b"}]})

    def test_samar_sesudah_rapi(self):
        j = self.kirim(isian=["oleh Budi  Santoso ,lalu"], samar="1",
                       kenal_nama=["Budi Santoso"]).get_json()
        self.assertEqual(samaran.gabung(j["isian"][0]["bagian"]), "oleh [NAMA_1], lalu")

    def test_huruf_tak_terlihat_dibuang(self):
        j = self.kirim(isian=["oleh bu\u200bdi"], samar="1", kenal_nama=["Budi"]).get_json()
        self.assertEqual(samaran.gabung(j["isian"][0]["bagian"]), "oleh [NAMA_1]")

    def test_nama_referensi_tersamar(self):
        k = db.sambung()
        k.execute("INSERT INTO ref_kecamatan (id, nama) VALUES (901, 'Kecamatan Karangan')")
        k.execute("INSERT INTO ref_desa (id, kecamatan_id, nama) VALUES (901, 901, 'Desa Karangan')")
        k.execute("INSERT INTO ref_desa_pejabat (desa_id, nama) VALUES (901, 'Karta Uji')")
        k.commit()
        k.close()
        j = self.kirim(isian=["surat dari karta uji"], samar="1").get_json()
        self.assertEqual(j["isian"][0]["bagian"][-1],
                         {"kode": "[NAMA_1]", "asli": "karta uji", "kunci": True})

    def test_buka_tidak_menembus_kunci(self):
        j = self.kirim(isian=["oleh Budi"], samar="1", kenal_nama=["Budi"], buka=["Budi"])
        self.assertEqual(samaran.gabung(j.get_json()["isian"][0]["bagian"]), "oleh [NAMA_1]")

    def test_tanda_mengikuti_teks_samar(self):
        satu = self.kirim(isian=["oleh ahmad"], samar="1").get_json()["tanda"]
        dua = self.kirim(isian=["oleh ahmad"], samar="1").get_json()["tanda"]
        beda = self.kirim(isian=["oleh ahmad"], samar="1", tutup=["ahmad"]).get_json()["tanda"]
        self.assertEqual(satu, dua)
        self.assertNotEqual(satu, beda)

    def test_pengenal_terlalu_panjang(self):
        j = self.kirim(isian=["a"], samar="1", kenal_lain=["x" * 20001])
        self.assertEqual(j.status_code, 413)
        self.assertIn("galat", j.get_json())


class UjiTombol(DasarWeb):
    PENGENAL = """penerima_nama kuasa_nama lain_nama bh_wakil_nama bh_notaris pendapat_nama
    sk_pejabat_nama penerima_alamat penerima_ttl lain_alamat lain_ttl bh_kedudukan batas_utara
    batas_timur batas_selatan batas_barat bh_akta_ubah_notaris
    bh_csr_notaris bh_notaris_kota bh_akta_ubah_notaris_kota bh_csr_notaris_kota""".split()

    def halaman(self, kunci):
        # setelan lingkungan mengalahkan .env, jadi isi .env tidak berpengaruh
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": kunci}):
            return self.klien(masuk=True).get("/berkas/baru").get_data(as_text=True)

    def test_tombol_ikut_setelan(self):
        self.assertEqual(self.halaman("").count("data-redaksi-samar"), 0)
        self.assertEqual(self.halaman("uji").count("data-redaksi-samar"), 2)

    def test_kunci_tidak_bocor(self):
        self.assertNotIn("rahasia-uji-123", self.halaman("rahasia-uji-123"))

    def test_medan_pengenal_ada(self):
        rincian_bh = {"bh_" + x[0] for x in db.KOLOM_BH_RINCIAN}
        # SK baru tampil sesudah berkas tersimpan, pendapat sesudah panitianya ada
        c = self.klien(masuk=True)
        j = c.post("/berkas/baru", data={"status": "draf", "jenis_kegiatan": "baru",
                                         "jenis_hak_dimohon": "HM", "penerima_nama": "Uji"})
        self.assertEqual(j.status_code, 303)
        isi = (c.get(j.headers["Location"]).get_data(as_text=True)
               + web._isi_pendapat())
        with open(os.path.join(jalur.STATIS, "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        js = js[js.index("PENGENAL_REDAKSI ="):][:1500]
        for nama in self.PENGENAL:
            with self.subTest(nama=nama):
                if nama not in rincian_bh:      # baru tampil pada Hak Pakai badan hukum
                    self.assertIn(f'name="{nama}"', isi)
                self.assertRegex(js, rf"\b{nama}\b")


if __name__ == "__main__":
    unittest.main()
