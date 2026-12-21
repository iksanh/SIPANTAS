# -*- coding: utf-8 -*-
"""Uji koreksi dokumen oleh Koorsub (berkas/koreksi.py, rute web, dan API HP).

    python -m unittest uji.uji_koreksi
"""
import io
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


class UjiTemuanTinjauan(DasarKoreksi):
    """Temuan pemeriksa akhir: urutan skema, balapan jawaban, kiriman ulang berbeda,
    berkas dihapus, dan klik ganda Siap koreksi."""

    def test_skema_tabel_dirujuk_sebelum_dipakai(self):
        """PostgreSQL menolak REFERENCES ke tabel yang belum dibuat (SQLite tidak)."""
        import re as _re
        dibuat = []
        for m in _re.finditer(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", db.SKEMA, _re.S):
            for rujuk in _re.findall(r"REFERENCES (\w+)\(", m.group(2)):
                if rujuk != m.group(1):
                    self.assertIn(rujuk, dibuat, f"{m.group(1)} merujuk {rujuk} sebelum dibuat")
            dibuat.append(m.group(1))
        self.assertIn("koreksi", dibuat)

    def test_kalah_balapan_tidak_menimpa_pdf_pemenang(self):
        b = self.putaran(self.berkas())[0]
        basi = dict(b)                                   # dibaca sebelum yang lain menjawab
        menang = self.jawab(b["id"], "perbaikan", "pertama", PDF + b" A")
        isi_folder = sorted(os.listdir(koreksi.DIR_KOREKSI))
        asli = koreksi.muat
        panggil = []

        def muat_basi(k, kid):
            panggil.append(kid)
            return basi if len(panggil) == 1 else asli(k, kid)
        with mock.patch.object(koreksi, "muat", side_effect=muat_basi):
            with self.assertRaisesRegex(ValueError, "sudah_diperiksa"):
                self.jawab(b["id"], "perbaikan", "kedua", PDF + b" B")
        self.assertEqual(sorted(os.listdir(koreksi.DIR_KOREKSI)), isi_folder)
        r = asli(db.sambung(), b["id"])
        self.assertEqual((r["komentar"], r["file_koreksi"]), ("pertama", menang["file_koreksi"]))
        with open(koreksi.jalur(r["file_koreksi"]), "rb") as fh:
            self.assertEqual(fh.read(), PDF + b" A")

    def test_kiriman_ulang_berbeda_ditolak(self):
        b = self.putaran(self.berkas())[0]
        self.jawab(b["id"], "perbaikan", "a", PDF + b" A")
        with self.assertRaisesRegex(ValueError, "sudah_diperiksa"):
            self.jawab(b["id"], "perbaikan", "a", PDF + b" B")
        with self.assertRaisesRegex(ValueError, "sudah_diperiksa"):
            self.jawab(b["id"], "perbaikan", "b", PDF + b" A")
        self.assertEqual(self.jawab(b["id"], "perbaikan", "a", PDF + b" A")["komentar"], "a")

    def test_hapus_berkas_membuang_pdf_koreksi(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        b = self.putaran(bid)
        self.jawab(b[0]["id"], "perbaikan", "", PDF + b" coretan")
        nama = [x["file_pdf"] for x in b] + [f"{b[0]['id']}-"]
        self.assertEqual(a.post(f"/berkas/{bid}/hapus").status_code, 303)
        sisa = os.listdir(koreksi.DIR_KOREKSI)
        for n in nama:
            self.assertFalse([f for f in sisa if f.startswith(n)], f"{n} masih ada")

    def test_tombol_siap_koreksi_sekali_kirim(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn('form="form-koreksi" data-sekali', h)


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


class UjiApi(DasarKoreksi):
    """Jalur HP: klien polos tanpa kuki, masuk dengan token Bearer."""

    def setUp(self):
        super().setUp()
        from flask.testing import FlaskClient
        from berkas import token_hp
        token_hp.lupakan_kegagalan()
        self.c = FlaskClient(self.app, self.app.response_class, use_cookies=False)
        self.sql("DELETE FROM token_hp")
        self.sql("DELETE FROM pengguna WHERE username IN ('koor','biasa')")
        for un, peran in (("koor", izin.KOORSUB), ("biasa", izin.PETUGAS)):
            self.sql("INSERT INTO pengguna (nama,username,sandi_hash,peran) VALUES (?,?,?,?)",
                     un.title(), un, db.hash_sandi("rahasia1"), peran)

    def token(self, un="koor"):
        j = self.c.post("/api/hp/masuk", json={"username": un, "sandi": "rahasia1"})
        self.assertEqual(j.status_code, 200)
        return {"Authorization": "Bearer " + j.json["token"]}

    def kirim(self, kid, kepala, **data):
        if "koreksi" in data:
            data["koreksi"] = (io.BytesIO(data["koreksi"]), "koreksi.pdf")
        return self.c.post(f"/api/hp/koreksi/{kid}", headers=kepala, data=data,
                           content_type="multipart/form-data")

    def test_api_daftar_untuk_koorsub(self):
        bid = self.berkas()
        b = self.putaran(bid)
        j = self.c.get("/api/hp/koreksi", headers=self.token())
        self.assertEqual(j.status_code, 200)
        mine = [x for x in j.json["koreksi"] if x["berkas_id"] == bid]
        self.assertEqual([x["id"] for x in mine], [x["id"] for x in b])
        self.assertEqual(set(mine[0]), {"id", "berkas_id", "nomor_berkas", "nama_pemohon",
                                        "jenis", "putaran", "dibuat_pada"})
        self.assertEqual(mine[0]["nama_pemohon"], "Uji Penerima")

    def test_api_petugas_403(self):
        j = self.c.get("/api/hp/koreksi", headers=self.token("biasa"))
        self.assertEqual((j.status_code, j.json["galat"]), (403, "bukan_koorsub"))

    def test_api_tanpa_token_401(self):
        j = self.c.get("/api/hp/koreksi")
        self.assertEqual((j.status_code, j.json["galat"]), (401, "token_tidak_berlaku"))
        self.assertEqual(self.c.get("/api/hp/koreksi/1/pdf").status_code, 401)
        self.assertEqual(self.kirim(1, {}, hasil="setuju").status_code, 401)

    def test_api_unduh_pdf(self):
        kid = self.putaran(self.berkas())[0]["id"]
        j = self.c.get(f"/api/hp/koreksi/{kid}/pdf", headers=self.token())
        self.assertEqual((j.status_code, j.mimetype, j.data), (200, "application/pdf", PDF))
        j = self.c.get("/api/hp/koreksi/999999/pdf", headers=self.token())
        self.assertEqual((j.status_code, j.json["galat"]), (404, "tidak_ada"))

    def test_api_jawab_perbaikan(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        kid = self.putaran(bid)[0]["id"]
        j = self.kirim(kid, self.token(), hasil="perbaikan", komentar="typo NIK",
                       koreksi=PDF + b" coretan")
        self.assertEqual(j.status_code, 200, j.get_data(as_text=True))
        self.assertEqual(j.json["status"], "perbaikan")
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn("typo NIK", h)
        self.assertIn("Koor", h)
        self.assertNotIn(kid, [x["id"] for x in self.c.get("/api/hp/koreksi", headers=self.token()).json["koreksi"]])

    def test_api_jawab_ulang_200(self):
        kid = self.putaran(self.berkas())[0]["id"]
        t = self.token()
        self.assertEqual(self.kirim(kid, t, hasil="setuju").status_code, 200)
        self.assertEqual(self.kirim(kid, t, hasil="setuju").status_code, 200)
        j = self.kirim(kid, t, hasil="perbaikan", koreksi=PDF)
        self.assertEqual((j.status_code, j.json["galat"]), (409, "sudah_diperiksa"))

    def test_api_jawab_batal_409(self):
        bid = self.berkas()
        kid = self.putaran(bid)[0]["id"]
        self.putaran(bid)
        j = self.kirim(kid, self.token(), hasil="setuju")
        self.assertEqual((j.status_code, j.json["galat"]), (409, "dibatalkan"))

    def test_api_permintaan_salah(self):
        kid = self.putaran(self.berkas())[0]["id"]
        t = self.token()
        j = self.kirim(kid, t, hasil="perbaikan")
        self.assertEqual((j.status_code, j.json["galat"]), (400, "permintaan_salah"))
        j = self.kirim(kid, t, hasil="perbaikan", koreksi=b"bukan pdf")
        self.assertEqual((j.status_code, j.json["galat"]), (400, "pdf_rusak"))
        j = self.kirim(999999, t, hasil="setuju")
        self.assertEqual((j.status_code, j.json["galat"]), (404, "tidak_ada"))

    def test_api_terlalu_besar_413(self):
        kid = self.putaran(self.berkas())[0]["id"]
        with mock.patch.object(koreksi, "MAKS_PDF", 1024):
            j = self.kirim(kid, self.token(), hasil="perbaikan", koreksi=PDF + b"x" * 4096)
        self.assertEqual((j.status_code, j.json["galat"]), (413, "terlalu_besar"))


if __name__ == "__main__":
    unittest.main()
