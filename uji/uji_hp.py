# -*- coding: utf-8 -*-
"""Uji jalur masuk untuk aplikasi HP (/api/hp/...).

Yang dijaga: tokennya benar-benar bisa dicabut, percobaan sandi dibatasi, dan
jalur ini tidak membuka apa pun di versi web.
"""
import datetime as dt
import os
import sys
import unittest
from unittest import mock

from flask.testing import FlaskClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, izin, token_hp                                # noqa: E402
from uji import uji_web                                              # noqa: E402


class Hp(uji_web.Dasar):
    def setUp(self):
        token_hp.lupakan_kegagalan()
        # Klien polos: aplikasi HP tidak punya kuki maupun token CSRF.
        self.c = FlaskClient(self.app, self.app.response_class, use_cookies=True)
        k = db.sambung()
        k.execute("DELETE FROM token_hp")
        k.execute("DELETE FROM pengguna WHERE username='budi'")
        k.execute("INSERT INTO pengguna (nama,username,sandi_hash,peran) VALUES (?,?,?,?)",
                  ("Budi", "budi", db.hash_sandi("rahasia1"), izin.PETUGAS))
        k.commit()
        k.close()

    def sql(self, kueri, *isi):
        k = db.sambung()
        try:
            r = k.execute(kueri, isi)
            hasil = r.fetchall() if kueri.startswith("SELECT") else None
            k.commit()
            return hasil
        finally:
            k.close()

    def masuk(self, sandi="rahasia1", username="budi"):
        return self.c.post("/api/hp/masuk", json={"username": username, "sandi": sandi})

    def akun(self, token):
        return self.c.get("/api/hp/akun", headers={"Authorization": f"Bearer {token}"})

    # ------------------------------------------------------------ masuk
    def test_masuk_memberi_token_dan_data_pengguna(self):
        j = self.masuk()
        self.assertEqual(j.status_code, 200)
        p = j.json["pengguna"]
        self.assertEqual((p["nama"], p["username"], p["peran"]), ("Budi", "budi", "petugas"))
        self.assertEqual(set(p), {"id", "nama", "username", "peran"})
        self.assertGreaterEqual(len(j.json["token"]), 40)
        self.assertNotIn("Set-Cookie", j.headers)

    def test_sandi_salah_dan_pengguna_tak_dikenal_dijawab_sama(self):
        a, b = self.masuk("salah"), self.masuk("salah", "tidakada")
        self.assertEqual((a.status_code, a.json), (401, {"galat": "sandi_salah"}))
        self.assertEqual((b.status_code, b.json), (a.status_code, a.json))

    def test_pengguna_nonaktif_ditolak(self):
        self.sql("UPDATE pengguna SET aktif=0 WHERE username='budi'")
        self.assertEqual(self.masuk().status_code, 401)

    def test_permintaan_rusak_dijawab_400(self):
        for isi in ({"data": "bukan json"}, {"json": []}, {"json": {"username": "budi"}},
                    {"json": {"username": 1, "sandi": ["x"]}},
                    {"json": {"username": "budi", "sandi": "x" * 20000}}):
            with self.subTest(isi=str(isi)[:40]):
                j = self.c.post("/api/hp/masuk", **isi)
                self.assertEqual((j.status_code, j.json), (400, {"galat": "permintaan_salah"}))

    def test_token_tidak_disimpan_apa_adanya(self):
        token = self.masuk().json["token"]
        baris = self.sql("SELECT * FROM token_hp")
        self.assertEqual(len(baris), 1)
        self.assertNotIn(token, [str(v) for v in dict(baris[0]).values()])

    # ------------------------------------------------------------ pembatasan
    def test_lima_kali_salah_dijeda_lima_belas_menit(self):
        for _ in range(5):
            self.assertEqual(self.masuk("salah").status_code, 401)
        j = self.masuk()                               # sandi benar pun ditahan
        self.assertEqual((j.status_code, j.json["galat"]), (429, "dijeda"))
        self.assertTrue(0 < j.json["tunggu_detik"] <= 15 * 60)

        nanti = token_hp.jam() + 15 * 60 + 1
        with mock.patch.object(token_hp, "jam", return_value=nanti):
            self.assertEqual(self.masuk().status_code, 200)

    def test_jeda_tidak_mengenai_pengguna_lain_dan_login_web(self):
        for _ in range(5):
            self.masuk("salah")
        self.assertEqual(self.masuk("admin123", "admin").status_code, 200)
        c = self.klien()
        self.assertEqual(c.post("/masuk", data={"username": "budi", "sandi": "rahasia1"})
                         .headers["Location"], "/berkas")

    def test_berhasil_masuk_menghapus_hitungan(self):
        for _ in range(4):
            self.masuk("salah")
        self.assertEqual(self.masuk().status_code, 200)
        self.assertEqual(self.masuk("salah").status_code, 401)
        self.assertEqual(self.masuk().status_code, 200)

    # ------------------------------------------------------------ akun
    def test_akun_dengan_token_yang_berlaku(self):
        m = self.masuk().json
        j = self.akun(m["token"])
        self.assertEqual((j.status_code, j.json), (200, {"pengguna": m["pengguna"]}))

    def test_tanpa_token_atau_token_ngawur_ditolak(self):
        for kepala in ({}, {"Authorization": "Bearer ngawur"}, {"Authorization": "Basic x"}):
            j = self.c.get("/api/hp/akun", headers=kepala)
            self.assertEqual((j.status_code, j.json), (401, {"galat": "token_tidak_berlaku"}))

    def test_token_kedaluwarsa_ditolak(self):
        token = self.masuk().json["token"]
        self.sql("UPDATE token_hp SET kedaluwarsa='2000-01-01 00:00:00'")
        self.assertEqual(self.akun(token).status_code, 401)

    def test_memakai_token_memperpanjang_masa_berlakunya(self):
        token = self.masuk().json["token"]
        besok = (dt.datetime.now() + dt.timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        self.sql("UPDATE token_hp SET kedaluwarsa=?", besok)
        self.assertEqual(self.akun(token).status_code, 200)
        batas = (dt.datetime.now() + dt.timedelta(days=29)).strftime("%Y-%m-%d %H:%M:%S")
        self.assertGreater(self.sql("SELECT kedaluwarsa FROM token_hp")[0]["kedaluwarsa"], batas)

    def test_menonaktifkan_pengguna_mematikan_token(self):
        token = self.masuk().json["token"]
        self.sql("UPDATE pengguna SET aktif=0 WHERE username='budi'")
        self.assertEqual(self.akun(token).status_code, 401)

    def test_mengganti_sandi_mematikan_token(self):
        token = self.masuk().json["token"]
        self.sql("UPDATE pengguna SET sandi_hash=? WHERE username='budi'", db.hash_sandi("baru"))
        self.assertEqual(self.akun(token).status_code, 401)

    def test_reset_oleh_admin_mematikan_token_dan_membuka_jeda(self):
        token = self.masuk().json["token"]
        for _ in range(token_hp.MAKS_SALAH):
            self.masuk("salah")
        self.assertEqual(self.masuk().status_code, 429)
        uid = self.sql("SELECT id FROM pengguna WHERE username='budi'")[0]["id"]
        self.klien(masuk=True).post("/pengguna/sandi",
                                    data={"id": uid, "sandi": "sandibaru9"})
        self.assertEqual(self.sql("SELECT * FROM token_hp WHERE pengguna_id=?", uid), [])
        self.assertEqual(self.akun(token).status_code, 401)
        self.assertEqual(self.masuk("sandibaru9").status_code, 200)

    # ------------------------------------------------------------ keluar
    def test_keluar_hanya_mematikan_token_itu(self):
        a, b = self.masuk().json["token"], self.masuk().json["token"]
        j = self.c.post("/api/hp/keluar", headers={"Authorization": f"Bearer {a}"})
        self.assertEqual((j.status_code, j.json), (200, {"ok": True}))
        self.assertEqual(self.akun(a).status_code, 401)
        self.assertEqual(self.akun(b).status_code, 200)

    def test_keluar_dengan_token_mati_tetap_berhasil(self):
        self.assertEqual(self.c.post("/api/hp/keluar").status_code, 200)

    # ------------------------------------------------------------ wilayah
    def wilayah(self, token):
        return self.c.get("/api/hp/wilayah", headers={"Authorization": f"Bearer {token}"})

    def test_wilayah_berisi_semua_desa_dengan_kecamatannya(self):
        k = db.sambung()
        kid = db.sisip_id(k, "INSERT INTO ref_kecamatan (nama) VALUES ('Kec Uji Wilayah')")
        did = db.sisip_id(k, "INSERT INTO ref_desa (nama,jenis,kecamatan_id) "
                             "VALUES ('Zebra','Kelurahan',?)", (kid,))
        k.commit()
        k.close()
        j = self.wilayah(self.masuk().json["token"])
        self.assertEqual(j.status_code, 200)
        self.assertIn({"id": did, "nama": "Zebra", "jenis": "Kelurahan",
                       "kecamatan": "Kec Uji Wilayah"}, j.json["desa"])
        self.assertEqual(len(j.json["desa"]), self.sql("SELECT COUNT(*) AS n FROM ref_desa")[0]["n"])

    def test_wilayah_perlu_token(self):
        j = self.wilayah("ngawur")
        self.assertEqual((j.status_code, j.json), (401, {"galat": "token_tidak_berlaku"}))

    # ------------------------------------------------------------ batas dengan web
    def test_token_hp_tidak_membuka_halaman_web(self):
        token = self.masuk().json["token"]
        kepala = {"Authorization": f"Bearer {token}", "Cookie": f"sesi={token}"}
        j = self.c.get("/berkas", headers=kepala)
        self.assertEqual((j.status_code, j.headers["Location"]), (303, "/masuk"))

    def test_kuki_sesi_web_tidak_berlaku_di_jalur_hp(self):
        self.assertEqual(self.klien(masuk=True).get("/api/hp/akun").status_code, 401)


if __name__ == "__main__":
    unittest.main()
