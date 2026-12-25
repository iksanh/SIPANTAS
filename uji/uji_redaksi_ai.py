# -*- coding: utf-8 -*-
"""Uji pemeriksaan redaksi dengan AI: jawaban, sambungan, rute, dan kebijakan privasi.

    python -m unittest uji.uji_redaksi_ai

Anthropic selalu dipalsukan; tidak ada permintaan ke internet. Datanya karangan.
"""
import contextlib
import io
import json
import os
import re
import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, redaksi, redaksi_ai, samaran                       # noqa: E402
from uji.uji_web import Dasar as DasarWeb                             # noqa: E402

ASAL = "Tanah di beli oleh [NAMA_1] dari [NAMA_2] tgl [TANGGAL_1], tidak dalam sengketa"
KASUS = [
    ("Tanah dibeli oleh [NAMA_1] dari [NAMA_2] tanggal [TANGGAL_1], tidak dalam sengketa", "baik"),
    ("Tanah dibeli oleh [NAMA_2] dari [NAMA_1] tanggal [TANGGAL_1], tidak dalam sengketa", "tolak"),
    ("Tanah dibeli oleh [NAMA_1] tanggal [TANGGAL_1], tidak dalam sengketa", "tolak"),
    ("Tanah dibeli oleh [NAMA_1] dari [NAMA_2] tanggal [TANGGAL_1] [NAMA_3], tidak dalam "
     "sengketa", "tolak"),
    ("Tanah dibeli oleh [NAMA_1] dari [NAMA_2] tahun 2005 tgl [TANGGAL_1], tidak dalam "
     "sengketa", "tolak"),
    ("", "tolak"),
    ("Tanah dibeli oleh [NAMA_1] dari [NAMA_2] tanggal [TANGGAL_1], dalam sengketa", "besar"),
    ("Tanah dibeli oleh [NAMA_1] dari [NAMA_2] di Mawar tgl [TANGGAL_1], tidak dalam "
     "sengketa", "besar"),
]
KUNCI = "rahasia-uji-123"


class UjiPeriksaJawaban(unittest.TestCase):
    def test_kasus(self):
        for jawaban, harap in KASUS:
            with self.subTest(jawaban=jawaban):
                self.assertEqual(redaksi.periksa_jawaban(ASAL, jawaban), harap)

    def test_bilangan_berubah(self):
        self.assertEqual(redaksi.periksa_jawaban("disaksikan dua orang saksi",
                                                 "disaksikan tiga orang saksi"), "besar")

    def test_jauh_berbeda(self):
        self.assertEqual(redaksi.periksa_jawaban("Surat keterangan waris",
                                                 "Bunga mekar di taman kota"), "besar")

    def test_typo_berhuruf_besar_yang_dibetulkan(self):
        self.assertEqual(redaksi.periksa_jawaban("Kwitasni jual beli tanah",
                                                 "Kwitansi jual beli tanah"), "baik")


    def test_makna_berubah(self):
        for asal, jawab in [
            ("[NAMA_1] menjual tanah kepada [NAMA_2]", "[NAMA_1] membeli tanah dari [NAMA_2]"),
            ("dibeli [NAMA_1] dari [NAMA_2]", "dibeli dari [NAMA_1] [NAMA_2]"),
            ("berbatasan sebelah utara", "berbatasan sebelah selatan"),
            ("warisan dari ayah pemohon", "hibah dari ibu pemohon"),
            ("sebelum tahun [ANGKA_1]", "setelah tahun [ANGKA_1]"),
            ("ahli waris dan pembeli", "ahli waris atau pembeli"),
            ("Tanah tdk dalam sengketa", "Tanah dalam sengketa"),
            ("Tanah blm dijual", "Tanah dijual"),
            ("tidak dijaminkan dan dalam sengketa", "dijaminkan dan tidak dalam sengketa"),
            ("Tanah dibeli. Tanah pernah dijaminkan pada bank", "Tanah dibeli."),
            ("dibuat oleh [NAMA_1]", "dibuat oleh [NAMA_1] dan telah dibayar lunas"),
            ("almarhum meninggal", "almarhumah meninggal"),
            ("oleh Abdulah Karim", "oleh Abdullah Karim"),
            ("atas [NAMA_1]", "atas nama [NAMA] [NAMA_1]"),
            ("tanah diwariskan kepada", "tanah mewariskan kepada"),
            ("Kwitansi [ANGKA_1]\nSurat [ANGKA_2]", "Kwitansi [ANGKA_1], Surat [ANGKA_2]"),
        ]:
            with self.subTest(asal=asal, jawab=jawab):
                self.assertEqual(redaksi.periksa_jawaban(asal, jawab), "besar")

    def test_perbaikan_ejaan_tetap_tercentang(self):
        from berkas.perkakas.uji_mutu_redaksi import CONTOH
        daftar = [(a.lower(), a.lower() + " ", p) for a, p in CONTOH if p]
        for asal, baru, pasangan in daftar:
            for salah, benar in pasangan:
                baru = baru.replace(salah, {"itansi": "kwitansi"}.get(benar, benar))
            asal, baru = (re.sub(r"\d+", "x", t).strip() for t in (asal, baru))
            with self.subTest(asal=asal):
                self.assertNotEqual(asal, baru)
                self.assertEqual(redaksi.periksa_jawaban(asal, baru), "baik")
        self.assertEqual(redaksi.periksa_jawaban(
            "yg di beli tgl [TANGGAL_1] tdk dlm sengketa",
            "yang dibeli tanggal [TANGGAL_1] tidak dalam sengketa"), "baik")

    def test_tulisan_panjang_tetap_cepat(self):
        kata = ("tanah dikuasai pemohon secara turun temurun sejak dahulu " * 400).split()
        baru = [k if i % 15 else "rumah" for i, k in enumerate(kata)]
        awal = time.perf_counter()
        self.assertEqual(redaksi.periksa_jawaban(" ".join(kata), " ".join(baru)), "besar")
        self.assertLess(time.perf_counter() - awal, 3)


def jawaban(perbaikan, henti="end_turn"):
    return SimpleNamespace(
        stop_reason=henti, usage=SimpleNamespace(input_tokens=11, output_tokens=7),
        content=[SimpleNamespace(type="thinking", thinking=""),
                 SimpleNamespace(type="text", text=json.dumps({"perbaikan": perbaikan}))])


class UjiSambungan(unittest.TestCase):
    def panggil(self, balasan, isian=("a", "", "c")):
        klien = mock.Mock()
        if isinstance(balasan, Exception):
            klien.messages.create.side_effect = balasan
        elif isinstance(balasan, list):
            klien.messages.create.side_effect = balasan
        else:
            klien.messages.create.return_value = balasan
        with mock.patch("berkas.redaksi_ai._klien", return_value=klien), \
                mock.patch.dict(os.environ, {"AI_MODEL": ""}):
            try:
                return redaksi_ai.perbaiki(list(isian))
            finally:
                self.kirim = klien.messages.create.call_args.kwargs
                self.kali = klien.messages.create.call_count

    def test_isi_permintaan(self):
        self.panggil(jawaban([]))
        self.assertEqual(self.kirim["model"], "claude-haiku-5-5")
        self.assertEqual(self.kirim["max_tokens"], 8000)
        self.assertEqual(self.kirim["output_config"]["effort"], redaksi_ai.USAHA)
        self.assertEqual(self.kirim["output_config"]["format"]["type"], "json_schema")
        self.assertFalse({"temperature", "top_p", "top_k", "thinking"} & set(self.kirim))
        self.assertEqual(json.loads(self.kirim["messages"][0]["content"]),
                         [{"nomor": 0, "teks": "a"}, {"nomor": 2, "teks": "c"}])

    def test_hasil_dibaca(self):
        self.assertEqual(self.panggil(jawaban([{"nomor": 2, "hasil": "b"}])),
                         ({2: "b"}, {"masuk": 11, "keluar": 7}))

    def test_nomor_tak_dikenal_dan_dobel(self):
        for salah in ([{"nomor": 9, "hasil": "b"}], [{"nomor": 1, "hasil": "b"}],
                      [{"nomor": 0, "hasil": "b"}, {"nomor": 0, "hasil": "d"}]):
            with self.subTest(salah=salah), self.assertRaises(redaksi_ai.Galat):
                self.panggil(jawaban(salah))

    def test_berhenti_tidak_wajar(self):
        jenis = []
        for henti in ("max_tokens", "refusal"):
            with self.assertRaises(redaksi_ai.Galat) as ex:
                self.panggil(jawaban([], henti))
            jenis.append(ex.exception.jenis)
            self.assertEqual(ex.exception.token, {"masuk": 11, "keluar": 7})   # tetap dibayar
        self.assertEqual(len(set(jenis)), 2)

    def test_galat_diterjemahkan(self):
        import anthropic

        def status(kelas, kode):
            return kelas(f"bocor {KUNCI}", body=None, response=mock.Mock(
                status_code=kode, headers={}))
        daftar = [status(anthropic.AuthenticationError, 401),
                  status(anthropic.RateLimitError, 429),
                  anthropic.APITimeoutError(request=mock.Mock()),
                  anthropic.APIConnectionError(message=f"bocor {KUNCI}", request=mock.Mock()),
                  status(anthropic.APIStatusError, 529)]
        pesan = []
        for galat in daftar:
            with self.subTest(galat=type(galat).__name__):
                with self.assertRaises(redaksi_ai.Galat) as ex:
                    self.panggil(galat)
                self.assertNotIn("bocor", str(ex.exception) + ex.exception.jenis)
                self.assertNotIn(KUNCI, str(ex.exception))
                pesan.append(str(ex.exception))
        self.assertEqual(len(set(pesan)), len(daftar))

    def test_diulang_sekali_kecuali_batas_pemakaian(self):
        import anthropic
        waktu = anthropic.APITimeoutError(request=mock.Mock())
        self.assertEqual(self.panggil([waktu, jawaban([])])[0], {})
        self.assertEqual(self.kali, 2)
        with self.assertRaises(redaksi_ai.Galat):
            self.panggil([waktu, waktu, jawaban([])])
        self.assertEqual(self.kali, 2)
        batas = anthropic.RateLimitError("x", body=None, response=mock.Mock(
            status_code=429, headers={"retry-after": "600"}))
        with self.assertRaises(redaksi_ai.Galat):
            self.panggil([batas, jawaban([])])
        self.assertEqual(self.kali, 1)

    def test_balasan_bukan_dari_anthropic(self):
        for balasan in ("<html>masuk wifi</html>", ValueError("bocor")):
            with self.subTest(balasan=balasan), self.assertRaises(redaksi_ai.Galat) as ex:
                self.panggil(balasan)
            self.assertEqual(ex.exception.jenis, "bentuk")

    def test_paket_tidak_terpasang(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaises(redaksi_ai.Galat) as ex:
                redaksi_ai.perbaiki(["a"])
        self.assertEqual(ex.exception.jenis, "paket")


class UjiRute(DasarWeb):
    ISIAN = "di beli Budi  Santoso NIK 7501010101010001"
    NAMA = "Budi Santoso"

    def setUp(self):
        p = mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": KUNCI})
        p.start()
        self.addCleanup(p.stop)
        self.c = self.klien(masuk=True)
        k = db.sambung()
        k.execute("DELETE FROM redaksi_diperiksa")
        k.execute("DELETE FROM redaksi_pemakaian")
        k.commit()
        k.close()

    def data(self, **ubah):
        d = {"isian": [self.ISIAN], "samar": "1", "kenal_nama": [self.NAMA]}
        d.update(ubah)
        return d

    def kirim(self, hasil=None, galat=None, tanda=None, c=None, **ubah):
        """(jawaban, tiruan perbaiki, log)"""
        c = c or self.c
        d = self.data(**ubah)
        if tanda is None:
            tanda = c.post("/berkas/redaksi/siapkan", data=d).get_json()["tanda"]
        tiruan = mock.Mock(return_value=(hasil or {}, {"masuk": 5, "keluar": 3}),
                           side_effect=galat)
        log = io.StringIO()
        with mock.patch("berkas.redaksi_ai.perbaiki", tiruan), contextlib.redirect_stdout(log):
            j = c.post("/berkas/redaksi/periksa", data=dict(d, tanda=tanda))
        return j, tiruan, log.getvalue()

    def test_data_asli_tidak_terkirim(self):
        j, tiruan, log = self.kirim()
        self.assertEqual(j.status_code, 200)
        self.assertEqual(tiruan.call_args.args, (["di beli [NAMA_1] NIK [ANGKA_1]"],))
        self.assertEqual(tiruan.call_args.kwargs, {})
        for rahasia in ("Budi", "7501", "beli", KUNCI):
            self.assertNotIn(rahasia, log)
        self.assertRegex(log, r"isian=1 masuk=5 keluar=3")

    def test_dikembalikan(self):
        j, _, _ = self.kirim({0: "dibeli [NAMA_1] NIK [ANGKA_1]"})
        self.assertEqual(j.get_json(), {"hemat": 0, "isian": [
            {"nomor": 0, "baru": "dibeli Budi Santoso NIK 7501010101010001", "status": "baik"}]})

    def test_tidak_diperiksa_dua_kali(self):
        usul = {0: "dibeli [NAMA_1] NIK [ANGKA_1]"}
        j1, _, _ = self.kirim(usul)
        self.assertEqual(j1.get_json()["hemat"], 0)
        j2, tiruan, log = self.kirim()                      # saran lama tampil lagi
        tiruan.assert_not_called()
        self.assertEqual(j2.get_json(), dict(j1.get_json(), hemat=1))
        self.assertIn("isian=0 masuk=0 keluar=0 hemat=1", log)
        # hasil yang sudah diterapkan juga tidak dikirim lagi, walau nama lain menyusul
        j3, tiruan, _ = self.kirim(isian=["dibeli Budi Santoso NIK 7501010101010001"])
        tiruan.assert_not_called()
        self.assertEqual(j3.get_json()["isian"][0]["baru"],
                         "dibeli Budi Santoso NIK 7501010101010001")

    def test_hanya_isian_baru_yang_dikirim(self):
        self.kirim({0: "dibeli [NAMA_1] NIK [ANGKA_1]"})
        # urutannya bergeser, jadi kodenya sekarang [NAMA_2] dan [ANGKA_2]
        j, tiruan, _ = self.kirim(
            {0: "dijual [NAMA_1] no. [ANGKA_1]"},
            isian=["di jual Siti Aminah no. 12", self.ISIAN],
            kenal_nama=["Siti Aminah", self.NAMA])
        self.assertEqual(tiruan.call_args.args, (["di jual [NAMA_1] no. [ANGKA_1]", ""],))
        self.assertEqual([h["baru"] for h in j.get_json()["isian"]],
                         ["dijual Siti Aminah no. 12",
                          "dibeli Budi Santoso NIK 7501010101010001"])
        self.assertEqual(j.get_json()["hemat"], 1)

    def test_ingatan_tidak_memuat_data_asli(self):
        self.kirim({0: "dibeli [NAMA_1] NIK [ANGKA_1]"})
        k = db.sambung()
        isi = " ".join(str(tuple(b)) for b in k.execute("SELECT * FROM redaksi_diperiksa"))
        k.close()
        self.assertIn("dibeli [NAMA_1] NIK [ANGKA_1]", isi)
        for rahasia in ("Budi", "7501"):
            self.assertNotIn(rahasia, isi)

    def test_yang_gagal_atau_ditolak_boleh_dicoba_lagi(self):
        self.kirim(galat=redaksi_ai.Galat("waktu", "Terlalu lama."))
        _, tiruan, _ = self.kirim({0: "NIK [ANGKA_1] dibeli [NAMA_1]"})
        tiruan.assert_called_once()
        _, tiruan, _ = self.kirim()
        tiruan.assert_called_once()

    def test_yang_ditolak_tidak_tercatat_bersama_yang_diterima(self):
        dua = [self.ISIAN, "di jual kepada tetangga"]
        self.kirim({0: "NIK [ANGKA_1] dibeli [NAMA_1]", 1: "dijual kepada tetangga"}, isian=dua)
        _, tiruan, _ = self.kirim(isian=dua)
        self.assertEqual(tiruan.call_args.args, (["di beli [NAMA_1] NIK [ANGKA_1]", ""],))

    def test_diperiksa_lagi_bila_model_berganti(self):
        self.kirim()
        with mock.patch.dict(os.environ, {"AI_MODEL": "model-lain"}):
            _, tiruan, _ = self.kirim()
        tiruan.assert_called_once()

    def test_ingatan_lama_dibuang(self):
        self.kirim()
        k = db.sambung()
        k.execute("UPDATE redaksi_diperiksa SET waktu='2020-01-01 00:00:00'")
        k.commit()
        self.kirim(isian=["kalimat lain"])
        sisa = k.execute("SELECT COUNT(*) FROM redaksi_diperiksa WHERE waktu < '2021'").fetchone()[0]
        k.close()
        self.assertEqual(sisa, 0)

    def test_tidak_berubah_hanya_rapi(self):
        j, _, _ = self.kirim()
        self.assertEqual(j.get_json()["isian"][0], {
            "nomor": 0, "baru": "di beli Budi Santoso NIK 7501010101010001", "status": "baik"})

    def test_kode_tertukar(self):
        j, _, _ = self.kirim({0: "NIK [ANGKA_1] dibeli [NAMA_1]"})
        self.assertEqual(j.get_json()["isian"][0], {
            "nomor": 0, "baru": "di beli Budi Santoso NIK 7501010101010001", "status": "tolak"})

    def test_tanda_tidak_cocok(self):
        for tanda in ("salah", ""):
            j, tiruan, _ = self.kirim(tanda=tanda)
            self.assertEqual(j.status_code, 409)
            tiruan.assert_not_called()

    def test_tanpa_kunci(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            j, tiruan, _ = self.kirim()
        self.assertEqual(j.status_code, 404)
        tiruan.assert_not_called()

    def test_galat_ai(self):
        j, _, log = self.kirim(galat=redaksi_ai.Galat("waktu", "Terlalu lama."))
        self.assertEqual((j.status_code, j.get_json()), (502, {"galat": "Terlalu lama."}))
        self.assertIn("galat=waktu", log)
        self.assertNotIn("Budi", log)

    def test_isian_kosong(self):
        j, tiruan, _ = self.kirim(isian=["", " "])
        self.assertEqual(j.status_code, 422)
        self.assertIn("galat", j.get_json())
        tiruan.assert_not_called()

    def test_sibuk(self):
        d = self.data()
        d["tanda"] = self.c.post("/berkas/redaksi/siapkan", data=d).get_json()["tanda"]
        klien = [self.klien(masuk=True) for _ in range(2)]
        mulai, lepas = threading.Barrier(3), threading.Event()

        def lama(_isian):
            mulai.wait(10)
            lepas.wait(10)
            return {}, {"masuk": 0, "keluar": 0}
        hasil = []
        with mock.patch("berkas.redaksi_ai.perbaiki", side_effect=lama):
            utas = [threading.Thread(target=lambda c=c: hasil.append(
                c.post("/berkas/redaksi/periksa", data=d).status_code)) for c in klien]
            for u in utas:
                u.start()
            mulai.wait(10)
            j = self.c.post("/berkas/redaksi/periksa", data=d)
            lepas.set()
            for u in utas:
                u.join(10)
        self.assertEqual(j.status_code, 503)
        self.assertEqual(hasil, [200, 200])
        self.assertEqual(self.kirim(isian=["kalimat lain"])[0].status_code, 200)   # jatahnya dilepas lagi

    def test_perlu_masuk_dan_token(self):
        j, tiruan, _ = self.kirim(tanda="x", c=self.klien())
        self.assertEqual(j.status_code, 303)
        j, tiruan, _ = self.kirim(tanda="x", _csrf="")
        self.assertEqual(j.status_code, 400)
        tiruan.assert_not_called()

    def pemakaian(self):
        k = db.sambung()
        try:
            return [dict(b) for b in k.execute("SELECT * FROM redaksi_pemakaian ORDER BY id")]
        finally:
            k.close()

    def test_pemakaian_dicatat(self):
        self.kirim()                                                    # 5 masuk, 3 keluar
        self.kirim()                                                    # dari ingatan
        self.kirim(isian=["lain"], galat=redaksi_ai.Galat("terpotong", "x",
                                                          {"masuk": 40, "keluar": 20}))
        b = self.pemakaian()
        self.assertEqual([(x["isian"], x["hemat"], x["masuk"], x["keluar"], x["galat"])
                          for x in b],
                         [(1, 0, 5, 3, None), (0, 1, 0, 0, None), (1, 0, 40, 20, "terpotong")])
        self.assertAlmostEqual(b[0]["biaya"], (5 * 0.10 + 3 * 0.50) / 1e6)
        self.assertTrue(all(x["pengguna_id"] for x in b))

    def test_halaman_pemakaian(self):
        k = db.sambung()
        for waktu, masuk in ((db.sekarang(), 12000), ("2020-01-05 08:00:00", 3000)):
            k.execute("INSERT INTO redaksi_pemakaian (waktu,isian,hemat,masuk,keluar,biaya) "
                      "VALUES (?,?,?,?,?,?)", (waktu, 2, 1, masuk, 500, 0.0015))
        k.commit()
        k.close()
        isi = self.c.get("/pengaturan").get_data(as_text=True)
        self.assertIn('id="p-ai"', isi)
        baris = re.findall(r"<tr><td>(Hari ini|Bulan ini|Total).*?</tr>", isi, re.S)
        self.assertEqual(baris, ["Hari ini", "Bulan ini", "Total"])
        for angka in ("12.000", "15.000", "$0,0015", "$0,0030"):
            self.assertIn(angka, isi)
        self.assertNotIn(KUNCI, isi)

    def test_halaman_pemakaian_kosong(self):
        isi = self.c.get("/pengaturan").get_data(as_text=True)
        self.assertIn("Belum ada pemakaian AI yang tercatat", isi)

    def test_petugas_tidak_melihat_pemakaian(self):
        from berkas import web
        isi = web.halaman_pengaturan({"id": 9, "nama": "Uji", "username": "uji",
                                      "peran": "petugas"}, {}, [])
        self.assertNotIn("p-ai", str(isi))

    def test_privasi_menyebut_ai(self):
        isi = self.klien().get("/privasi").get_data(as_text=True)
        for kata in ("layanan kecerdasan buatan", "disamarkan", "Anthropic", "26 Desember 2026"):
            self.assertIn(kata, isi)


if __name__ == "__main__":
    unittest.main()
