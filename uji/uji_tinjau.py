# -*- coding: utf-8 -*-
"""Uji berkas tinjau lapang: tanda di web, otomatis dari cetak, API HP, foto tim.

    python -m unittest uji.uji_tinjau
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from flask.testing import FlaskClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, foto_hp, izin, token_hp                       # noqa: E402
from berkas.dokumen import terbitkan                                  # noqa: E402
from uji import uji_web                                               # noqa: E402
from uji.uji_foto_hp import jpeg                                      # noqa: E402



class DasarTinjau(uji_web.Dasar):
    petugas = uji_web.Rbac.petugas
    buat_berkas = uji_web.Rbac.buat_berkas
    berkas_yatim = uji_web.Rbac.berkas_yatim

    def sql(self, kueri, *isi):
        k = db.sambung()
        try:
            r = k.execute(kueri, isi)
            hasil = r.fetchall() if kueri.lstrip().upper().startswith("SELECT") else None
            k.commit()
            return hasil
        finally:
            k.close()

    def tanda(self, bid):
        return self.sql("SELECT tinjau_lapang FROM berkas WHERE id=?", bid)[0][0]


class UjiTanda(DasarTinjau):
    def test_kolom_ada_setelah_migrasi(self):
        k = db.sambung()
        try:
            self.assertIn("tinjau_lapang", db.kolom_tabel(k, "berkas"))
        finally:
            k.close()

    def test_centang_disimpan_dan_dicabut(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        self.assertEqual(self.tanda(bid), 0)
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn('name="tinjau_lapang" value="1"', h)
        dasar = {"status": "draf", "jenis_kegiatan": "baru", "penerima_nama": "Uji Penerima"}
        a.post(f"/berkas/{bid}", data=dict(dasar, tinjau_lapang=["0", "1"]))
        self.assertEqual(self.tanda(bid), 1)
        self.assertIn('name="tinjau_lapang" value="1" checked', a.get(f"/berkas/{bid}").get_data(as_text=True))
        a.post(f"/berkas/{bid}", data=dict(dasar, tinjau_lapang=["0"]))
        self.assertEqual(self.tanda(bid), 0)

    def test_formulir_tanpa_medan_tidak_mengubah(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", bid)
        a.post(f"/berkas/{bid}", data={"status": "draf", "jenis_kegiatan": "baru",
                                       "penerima_nama": "Uji Penerima"})
        self.assertEqual(self.tanda(bid), 1)

    def test_surat_tugas_memasang_bap_mencabut(self):
        bid = self.buat_berkas(self.klien(masuk=True))

        def rakit(k, berkas_id, jenis, tujuan=None):
            jalur = os.path.join(tempfile.gettempdir(), f"uji-tinjau-{berkas_id}-{jenis}.docx")
            with open(jalur, "wb") as fh:
                fh.write(b"docx")
            return jalur, {"nomor_risalah": "", "nomor_sk": ""}, {}
        with mock.patch.object(terbitkan, "rakit", side_effect=rakit):
            k = db.sambung()
            try:
                terbitkan.terbitkan(k, bid, "surat_tugas")
                self.assertEqual(self.tanda(bid), 1)
                terbitkan.terbitkan(k, bid, "bap")
                self.assertEqual(self.tanda(bid), 0)
            finally:
                k.close()

    def test_cetak_ulang_surat_tugas_setelah_bap_tidak_memasang(self):
        bid = self.buat_berkas(self.klien(masuk=True))

        def rakit(k, berkas_id, jenis, tujuan=None):
            jalur = os.path.join(tempfile.gettempdir(), f"uji-tinjau-{berkas_id}-{jenis}.docx")
            with open(jalur, "wb") as fh:
                fh.write(b"docx")
            return jalur, {"nomor_risalah": "", "nomor_sk": ""}, {}
        with mock.patch.object(terbitkan, "rakit", side_effect=rakit):
            k = db.sambung()
            try:
                for jenis in ("surat_tugas", "bap", "surat_tugas"):
                    terbitkan.terbitkan(k, bid, jenis)
            finally:
                k.close()
        self.assertEqual(self.tanda(bid), 0)


class UjiTurunLapangKolektif(DasarTinjau):
    """Tandai banyak berkas sekaligus dari daftar; yang sudah berfoto ditolak."""

    def setUp(self):
        self.sql("DELETE FROM foto_hp")
        self.sql("DELETE FROM foto_lapang")
        self.sql("UPDATE berkas SET tinjau_lapang=0")

    def foto(self, bid):
        self.sql("INSERT INTO foto_lapang (berkas_id,nama_file) VALUES (?,'uji.jpg')", bid)

    def foto_dari_hp(self, bid, kunci):
        uid = self.sql("SELECT id FROM pengguna WHERE username='admin'")[0][0]
        self.sql("INSERT INTO foto_hp (kunci,pengguna_id,berkas_id,nomor_berkas,diambil,nama_file,"
                 "diterima) VALUES (?,?,?,'1','2026-12-21 10:00:00','x.jpg','2026-12-21 10:00:00')",
                 kunci, uid, bid)

    def tandai(self, c, ids, siap="1", kembali="/berkas"):
        j = c.post("/berkas/turun-lapang", data={"id": [str(x) for x in ids], "siap": siap,
                                                 "kembali": kembali})
        self.assertEqual(j.status_code, 303)
        return j.headers["Location"]

    def baris(self, h, bid):
        """Baris tabel satu berkas di halaman daftar."""
        i = h.index(f'name="id" value="{bid}"')
        return h[h.rindex("<tr>", 0, i):h.index("</tr>", i)]

    def test_menandai_banyak_dan_melewati_yang_berfoto(self):
        a = self.klien(masuk=True)
        satu, dua, berfoto, dari_hp = (self.buat_berkas(a) for _ in range(4))
        self.foto(berfoto)
        self.foto_dari_hp(dari_hp, "kolektif-1")
        tuju = self.tandai(a, [satu, dua, berfoto, dari_hp], kembali="/berkas?hak=HM")
        self.assertEqual([self.tanda(x) for x in (satu, dua, berfoto, dari_hp)], [1, 1, 0, 0])
        self.assertIn("hak=HM", tuju)
        h = a.get(tuju).get_data(as_text=True)
        self.assertIn("2 berkas ditandai siap turun lapang", h)
        self.assertIn(f"sudah punya foto: {berfoto:04d}, {dari_hp:04d}", h)

    def test_semua_berfoto_menjadi_galat(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        self.foto(bid)
        self.assertIn("galat=", self.tandai(a, [bid]))
        self.assertIn("galat=", self.tandai(a, []))

    def test_membatalkan_banyak(self):
        a = self.klien(masuk=True)
        satu, berfoto = self.buat_berkas(a), self.buat_berkas(a)
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id IN (?,?)", satu, berfoto)
        self.foto(berfoto)
        tanpa_tanda = self.buat_berkas(a)
        h = a.get(self.tandai(a, [satu, berfoto, tanpa_tanda], siap="0")).get_data(as_text=True)
        self.assertEqual([self.tanda(satu), self.tanda(berfoto)], [0, 0])
        self.assertIn("dilepas dari 2 berkas", h)

    def test_yang_sudah_bertanda_tidak_dihitung_lagi(self):
        a = self.klien(masuk=True)
        lama, baru = self.buat_berkas(a), self.buat_berkas(a)
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", lama)
        h = a.get(self.tandai(a, [lama, baru])).get_data(as_text=True)
        self.assertIn("1 berkas ditandai siap turun lapang", h)
        self.assertEqual([self.tanda(lama), self.tanda(baru)], [1, 1])

    def test_hak_akses(self):
        lain = self.petugas("lapang_lain")
        milik_lain = self.buat_berkas(lain)
        c = self.petugas("lapang_saya")
        sendiri, yatim = self.buat_berkas(c), self.berkas_yatim()
        # Arsip tanpa pemilik boleh dilihat petugas tetapi tidak diubah: dilewati.
        self.tandai(c, [sendiri, yatim])
        self.assertEqual([self.tanda(sendiri), self.tanda(yatim)], [1, 0])
        # Berkas orang lain: seluruh permintaan ditolak, tidak ada yang berubah.
        self.sql("UPDATE berkas SET tinjau_lapang=0")
        j = c.post("/berkas/turun-lapang", data={"id": [str(sendiri), str(milik_lain)], "siap": "1"})
        self.assertIn("galat=", j.headers["Location"])      # aplikasi.py: 403 pada POST dialihkan
        self.assertEqual([self.tanda(sendiri), self.tanda(milik_lain)], [0, 0])

    def test_tag_dan_saringan_di_daftar(self):
        a = self.klien(masuk=True)
        belum, siap, sudah = (self.buat_berkas(a) for _ in range(3))
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", siap)
        self.foto(sudah)
        self.foto_dari_hp(sudah, "kolektif-2")
        h = a.get("/berkas?per=100").get_data(as_text=True)
        self.assertIn("Siap turun lapang", self.baris(h, siap))
        self.assertIn("Sudah turun lapang · 2 foto", self.baris(h, sudah))
        self.assertNotIn("turun lapang", self.baris(h, belum))
        for nilai, ada in (("belum", belum), ("siap", siap), ("sudah", sudah)):
            h = a.get(f"/berkas?per=100&lapang={nilai}").get_data(as_text=True)
            for bid in (belum, siap, sudah):
                (self.assertIn if bid == ada else self.assertNotIn)(
                    f'name="id" value="{bid}"', h, (nilai, bid))

    def test_foto_hp_yang_sudah_dipakai_tidak_dihitung_dua_kali(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        self.foto(bid)
        self.foto_dari_hp(bid, "kolektif-3")
        self.sql("UPDATE foto_hp SET dipakai_foto_id=(SELECT MAX(id) FROM foto_lapang) "
                 "WHERE kunci='kolektif-3'")
        h = a.get("/berkas?per=100").get_data(as_text=True)
        self.assertIn("Sudah turun lapang · 1 foto", self.baris(h, bid))

    def test_centang_di_formulir_ikut_aturan_foto(self):
        a = self.klien(masuk=True)
        bid = self.buat_berkas(a)
        self.foto(bid)
        h = a.get(f"/berkas/{bid}").get_data(as_text=True)
        self.assertIn('name="tinjau_lapang" value="1" disabled', h)
        self.assertIn("Sudah turun lapang · 1 foto", h)
        dasar = {"status": "draf", "jenis_kegiatan": "baru", "penerima_nama": "Uji Penerima",
                 "tinjau_lapang": ["0", "1"]}
        a.post(f"/berkas/{bid}", data=dasar)
        self.assertEqual(self.tanda(bid), 0)
        # Yang sudah bertanda sebelum fotonya masuk tidak lepas sendiri: tim masih memotret.
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", bid)
        a.post(f"/berkas/{bid}", data=dasar)
        self.assertEqual(self.tanda(bid), 1)

    def test_surat_tugas_tidak_memasang_bila_sudah_berfoto(self):
        bid = self.buat_berkas(self.klien(masuk=True))
        self.foto(bid)

        def rakit(k, berkas_id, jenis, tujuan=None):
            jalur = os.path.join(tempfile.gettempdir(), f"uji-tinjau-{berkas_id}-{jenis}.docx")
            with open(jalur, "wb") as fh:
                fh.write(b"docx")
            return jalur, {"nomor_risalah": "", "nomor_sk": ""}, {}
        with mock.patch.object(terbitkan, "rakit", side_effect=rakit):
            k = db.sambung()
            try:
                terbitkan.terbitkan(k, bid, "surat_tugas")
            finally:
                k.close()
        self.assertEqual(self.tanda(bid), 0)


class UjiApi(DasarTinjau):
    def setUp(self):
        token_hp.lupakan_kegagalan()
        self.c = FlaskClient(self.app, self.app.response_class, use_cookies=False)
        self.sql("DELETE FROM token_hp")
        self.sql("DELETE FROM foto_hp")
        self.sql("UPDATE berkas SET tinjau_lapang=0")
        self.sql("DELETE FROM dokumen_terbit")
        for un in ("ani", "budi"):
            if not self.sql("SELECT id FROM pengguna WHERE username=?", un):
                self.sql("INSERT INTO pengguna (nama,username,sandi_hash,peran) VALUES (?,?,?,?)",
                         un.title(), un, db.hash_sandi("rahasia1"), izin.PETUGAS)
        self.sql("UPDATE pengguna SET aktif=1 WHERE username IN ('ani','budi')")
        self._dir = foto_hp.DIR
        foto_hp.DIR = tempfile.mkdtemp(prefix="uji-tinjau-foto-")

    def tearDown(self):
        shutil.rmtree(foto_hp.DIR, ignore_errors=True)
        foto_hp.DIR = self._dir

    def token(self, un):
        j = self.c.post("/api/hp/masuk", json={"username": un, "sandi": "rahasia1"})
        self.assertEqual(j.status_code, 200)
        return {"Authorization": "Bearer " + j.json["token"]}

    def berkas_ani(self, bertanda=True, nomor="77/2026"):
        """Berkas milik Ani, bernomor dan ber-NIB, lewat web supaya datanya lengkap."""
        uid = self.sql("SELECT id FROM pengguna WHERE username='ani'")[0][0]
        bid = self.buat_berkas(self.klien(masuk=True))
        self.sql("UPDATE berkas SET dibuat_oleh=?, nomor_berkas=?, tinjau_lapang=? WHERE id=?",
                 uid, nomor, 1 if bertanda else 0, bid)
        self.sql("UPDATE bidang_tanah SET nib=? WHERE berkas_id=?", "30.05.02.10.00571", bid)
        return bid

    def kirim_foto(self, kepala, bid, nomor="77/2026", kunci="kunci-k1"):
        return self.c.post("/api/hp/foto", headers=kepala, content_type="multipart/form-data", data={
            "kunci": kunci, "nomor_berkas": nomor, "berkas_id": str(bid), "diambil": "1766300000000",
            "foto": (io.BytesIO(jpeg()), f"{kunci}.jpg")})

    def daftar(self, un="budi"):
        j = self.c.get("/api/hp/tinjau", headers=self.token(un))
        self.assertEqual(j.status_code, 200, j.get_data(as_text=True))
        return j.json

    def test_api_daftar_tinjau(self):
        bid = self.berkas_ani()
        self.berkas_ani(bertanda=False, nomor="78/2026")
        j = self.daftar()
        self.assertEqual(j["minimal"], 4)
        self.assertEqual([b["id"] for b in j["berkas"]], [bid])
        b = j["berkas"][0]
        self.assertEqual(set(b), {"id", "nomor_berkas", "nib", "desa", "desa_jenis", "kecamatan",
                                  "pemohon", "foto_masuk", "pemotret", "kunci"})
        self.assertEqual((b["nomor_berkas"], b["nib"], b["pemohon"], b["foto_masuk"], b["pemotret"]),
                         ("77/2026", "30.05.02.10.00571", "Uji Penerima", 0, []))

    def test_api_tanpa_token_401(self):
        j = self.c.get("/api/hp/tinjau")
        self.assertEqual((j.status_code, j.json["galat"]), (401, "token_tidak_berlaku"))

    def test_foto_tim_masuk_ke_berkas_bertanda(self):
        bid = self.berkas_ani()
        j = self.kirim_foto(self.token("budi"), bid)
        self.assertEqual(j.status_code, 200, j.get_data(as_text=True))
        self.assertTrue(j.json["terhubung"])
        self.assertEqual(self.sql("SELECT berkas_id FROM foto_hp WHERE kunci='kunci-k1'")[0][0], bid)

    def test_foto_tim_lewat_nomor_saja(self):
        bid = self.berkas_ani()
        j = self.kirim_foto(self.token("budi"), 0, kunci="kunci-k3")
        self.assertTrue(j.json["terhubung"])
        self.assertEqual(self.sql("SELECT berkas_id FROM foto_hp WHERE kunci='kunci-k3'")[0][0], bid)

    def test_foto_berkas_tak_bertanda_milik_orang_lain_tidak_terhubung(self):
        bid = self.berkas_ani(bertanda=False)
        j = self.kirim_foto(self.token("budi"), bid, kunci="kunci-k2")
        self.assertEqual(j.status_code, 200)
        self.assertFalse(j.json["terhubung"])

    def test_hitungan_pemotret(self):
        bid = self.berkas_ani()
        tb, ta = self.token("budi"), self.token("ani")
        for kunci in ("kunci-b1", "kunci-b2"):
            self.kirim_foto(tb, bid, kunci=kunci)
        self.kirim_foto(ta, bid, kunci="kunci-a1")
        self.sql("DELETE FROM token_hp")
        b = self.daftar("ani")["berkas"][0]
        self.assertEqual(b["foto_masuk"], 3)
        self.assertEqual([(p["nama"], p["jumlah"]) for p in b["pemotret"]], [("Budi", 2), ("Ani", 1)])
        self.assertTrue(all(p["terakhir"] for p in b["pemotret"]))
        # HP menghitung sendiri fotonya yang belum sampai: kunci foto yang sudah diterima
        self.assertEqual(sorted(b["kunci"]), ["kunci-a1", "kunci-b1", "kunci-b2"])

    def test_pemotret_dihapus_tetap_terhitung(self):
        bid = self.berkas_ani()
        self.kirim_foto(self.token("budi"), bid, kunci="kunci-x1")
        self.sql("UPDATE pengguna SET aktif=0 WHERE username='budi'")
        b = self.daftar("ani")["berkas"][0]
        self.assertEqual(b["foto_masuk"], 1)

    def test_berkas_yatim_bertanda_terlihat(self):
        bid = self.berkas_yatim()
        self.sql("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", bid)
        self.assertIn(bid, [b["id"] for b in self.daftar()["berkas"]])

    def test_foto_terlambat_setelah_bap_tetap_terhubung(self):
        """HP Budi baru dapat sinyal setelah Ani mencetak BAP (tanda sudah lepas)."""
        bid = self.berkas_ani()
        self.sql("INSERT INTO dokumen_terbit (berkas_id,jenis_dokumen,nama_file) VALUES (?,?,?)",
                 bid, "surat_tugas", "st.docx")
        self.sql("UPDATE berkas SET tinjau_lapang=0 WHERE id=?", bid)
        j = self.kirim_foto(self.token("budi"), bid, kunci="kunci-telat")
        self.assertTrue(j.json["terhubung"])

    def test_nomor_kembar_milik_sendiri_didahulukan(self):
        self.berkas_ani(nomor="90/2026")
        uid = self.sql("SELECT id FROM pengguna WHERE username='budi'")[0][0]
        milik = self.buat_berkas(self.klien(masuk=True))
        self.sql("UPDATE berkas SET dibuat_oleh=?, nomor_berkas='90/2026' WHERE id=?", uid, milik)
        j = self.kirim_foto(self.token("budi"), 0, nomor="90/2026", kunci="kunci-kembar")
        self.assertTrue(j.json["terhubung"])
        self.assertEqual(self.sql("SELECT berkas_id FROM foto_hp WHERE kunci='kunci-kembar'")[0][0], milik)


class UjiWebTautkan(DasarTinjau):
    def test_tautkan_lewat_web_ke_berkas_tim(self):
        a = self.klien(masuk=True)
        pemilik = self.petugas("tinjau_pemilik")
        bid = self.buat_berkas(pemilik)
        self.sql("UPDATE berkas SET nomor_berkas='55/2026', tinjau_lapang=1 WHERE id=?", bid)
        tim = self.petugas("tinjau_tim")
        uid = self.sql("SELECT id FROM pengguna WHERE username='tinjau_tim'")[0][0]
        self.sql("INSERT INTO foto_hp (kunci,pengguna_id,nomor_berkas,diambil,nama_file,diterima) "
                 "VALUES ('kunci-web-1',?,'55','2026-12-21 10:00:00','x.jpg','2026-12-21 10:00:00')", uid)
        fid = self.sql("SELECT id FROM foto_hp WHERE kunci='kunci-web-1'")[0][0]
        self.assertIn(f'value="{bid:04d} · 55/2026"', tim.get("/foto-hp?tampil=belum").get_data(as_text=True))
        j = tim.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": str(fid),
                                            "berkas": f"{bid:04d} · 55/2026"})
        self.assertEqual(j.status_code, 303)
        self.assertEqual(self.sql("SELECT berkas_id FROM foto_hp WHERE id=?", fid)[0][0], bid)
        self.assertEqual(tim.get(j.headers["Location"]).status_code, 200)
        self.assertNotIn("berkas=", j.headers["Location"])


if __name__ == "__main__":
    unittest.main()
