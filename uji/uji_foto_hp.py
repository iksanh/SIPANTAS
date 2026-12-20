# -*- coding: utf-8 -*-
"""Uji foto dari aplikasi HP: kiriman /api/hp/foto dan halaman /foto-hp.

Yang dijaga: foto tidak pernah tersimpan dua kali, tidak masuk ke lampiran BAP
tanpa ditekan Pakai, dan tidak menyeberang ke berkas petugas lain.
"""
import io
import os
import re
import shutil
import sys
import tempfile
import urllib.parse as up
import unittest
from unittest import mock

from flask.testing import FlaskClient
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, foto_hp, izin, token_hp                       # noqa: E402
from berkas.dokumen import foto                                      # noqa: E402
from uji import uji_web                                              # noqa: E402

KUNCI = "0b8f6c1e-1111-4222-8333-444455556666"


def jpeg(ukuran=(40, 30)):
    b = io.BytesIO()
    Image.new("RGB", ukuran, "green").save(b, "JPEG")
    return b.getvalue()


class DasarFoto(uji_web.Dasar):
    def setUp(self):
        token_hp.lupakan_kegagalan()
        self.dir_foto = tempfile.mkdtemp(prefix="uji-foto-hp-")
        self.addCleanup(shutil.rmtree, self.dir_foto, True)
        for modul, nama, nilai in ((foto, "DIR_FOTO", self.dir_foto),
                                   (foto_hp, "DIR", os.path.join(self.dir_foto, "hp"))):
            p = mock.patch.object(modul, nama, nilai)
            p.start()
            self.addCleanup(p.stop)
        for t in ("foto_hp", "foto_lapang", "berkas", "token_hp", "sesi"):
            self.sql(f"DELETE FROM {t}")
        self.sql("DELETE FROM pengguna WHERE username IN ('budi','siti')")
        self.budi = self._pengguna("Budi", "budi")
        self.siti = self._pengguna("Siti", "siti")
        self.hp = FlaskClient(self.app, self.app.response_class)
        self.token = self.hp.post("/api/hp/masuk", json={
            "username": "budi", "sandi": "rahasia1"}).json["token"]

    def sql(self, kueri, *isi):
        k = db.sambung()
        try:
            r = k.execute(kueri, isi)
            hasil = [dict(x) for x in r.fetchall()] if kueri.startswith("SELECT") else None
            k.commit()
            return hasil
        finally:
            k.close()

    def _sisip(self, kueri, *isi):
        k = db.sambung()
        try:
            n = db.sisip_id(k, kueri, isi)
            k.commit()
            return n
        finally:
            k.close()

    def _pengguna(self, nama, un):
        return self._sisip("INSERT INTO pengguna (nama,username,sandi_hash,peran) VALUES (?,?,?,?)",
                           nama, un, db.hash_sandi("rahasia1"), izin.PETUGAS)

    def berkas(self, nomor, pemilik):
        return self._sisip("INSERT INTO berkas (nomor_berkas,jenis_hak_dimohon,dibuat_oleh) "
                           "VALUES (?,'HM',?)", nomor, pemilik)

    def kirim(self, token=None, gambar=None, **ubah):
        isi = {"kunci": KUNCI, "nomor_berkas": "123/2026", "catatan": "Patok utara",
               "diambil": "1797684000000", "lat": "0.556174", "lon": "123.133001",
               "akurasi": "8.5", "foto": (io.BytesIO(jpeg() if gambar is None else gambar), "a.jpg")}
        isi.update(ubah)
        return self.hp.post("/api/hp/foto",
                            data={n: v for n, v in isi.items() if v is not None},
                            headers={"Authorization": f"Bearer {token or self.token}"})

    def web(self, username="budi", sandi="rahasia1"):
        c = self.app.test_client()
        c.get("/masuk")
        self.assertEqual(c.post("/masuk", data={"username": username, "sandi": sandi}).status_code, 303)
        c.segarkan()
        return c

    def baris(self):
        return self.sql("SELECT * FROM foto_hp ORDER BY id")

    def berkas_di_disk(self):
        return sorted(os.listdir(foto_hp.DIR)) if os.path.isdir(foto_hp.DIR) else []


class Kirim(DasarFoto):
    def test_tersimpan_lengkap(self):
        isi = jpeg()
        j = self.kirim(gambar=isi)
        self.assertEqual(j.status_code, 200)
        (b,) = self.baris()
        self.assertEqual(j.json, {"id": b["id"], "terhubung": False})
        self.assertEqual((b["kunci"], b["pengguna_id"], b["berkas_id"], b["nomor_berkas"],
                          b["catatan"], b["diambil"]),
                         (KUNCI, self.budi, None, "123/2026", "Patok utara", "2026-12-19 20:40:00"))
        self.assertEqual((b["lat"], b["lon"], b["akurasi"]), (0.556174, 123.133001, 8.5))
        with open(foto_hp.jalur(b["nama_file"]), "rb") as fh:
            self.assertEqual(fh.read(), isi)

    def test_tanpa_lokasi_dan_catatan(self):
        self.assertEqual(self.kirim(lat=None, lon=None, akurasi=None, catatan=None).status_code, 200)
        (b,) = self.baris()
        self.assertEqual((b["lat"], b["lon"], b["akurasi"], b["catatan"]), (None,) * 4)

    def test_kiriman_ulang_tidak_dobel(self):
        a, b = self.kirim(), self.kirim()
        self.assertEqual((b.status_code, b.json), (200, a.json))
        self.assertEqual(len(self.baris()), 1)
        self.assertEqual(len(self.berkas_di_disk()), 1)

    def test_tanpa_token_ditolak(self):
        j = self.kirim(token="ngawur")
        self.assertEqual((j.status_code, j.json), (401, {"galat": "token_tidak_berlaku"}))
        self.assertEqual(self.baris(), [])

    def test_isian_salah_ditolak(self):
        for ubah in ({"kunci": None}, {"kunci": "../../x"}, {"nomor_berkas": "  "}, {"diambil": "kemarin"},
                     {"diambil": "9" * 30}, {"lat": "91"}, {"lon": "nan"}, {"lat": None},
                     {"akurasi": "-1"}, {"foto": None}, {"nomor_berkas": "x" * 500}):
            with self.subTest(ubah=ubah):
                j = self.kirim(**ubah)
                self.assertEqual((j.status_code, j.json), (400, {"galat": "permintaan_salah"}))
        self.assertEqual((self.baris(), self.berkas_di_disk()), ([], []))

    def test_bukan_jpeg_ditolak(self):
        for isi in (b"", b"<html>", jpeg()[:60]):
            j = self.kirim(gambar=isi)
            self.assertEqual((j.status_code, j.json), (400, {"galat": "foto_rusak"}))
        self.assertEqual(self.berkas_di_disk(), [])

    def test_terlalu_besar_ditolak_413(self):
        with mock.patch.object(foto_hp, "MAKS_KIRIMAN", 2000):
            j = self.kirim(gambar=jpeg() + b"\0" * 5000)
        self.assertEqual((j.status_code, j.json), (413, {"galat": "terlalu_besar"}))


class Hubungan(DasarFoto):
    def test_cocok_dengan_satu_berkas_miliknya(self):
        bid = self.berkas("123/2026", self.budi)
        self.assertTrue(self.kirim(nomor_berkas=" 123 / 2026 ").json["terhubung"])
        self.assertEqual(self.baris()[0]["berkas_id"], bid)
        # Belum menjadi lampiran BAP
        self.assertEqual(self.sql("SELECT * FROM foto_lapang"), [])

    def test_berkas_petugas_lain_arsip_dan_nomor_kembar_tidak_terhubung(self):
        self.berkas("1/2026", self.siti)
        self.berkas("2/2026", None)
        self.berkas("3/2026", self.budi)
        self.berkas("3/2026", self.budi)
        for i in (1, 2, 3):
            j = self.kirim(kunci=KUNCI[:-1] + str(i), nomor_berkas=f"{i}/2026")
            self.assertEqual((j.status_code, j.json["terhubung"]), (200, False), i)

    def test_berkas_dihapus_fotonya_kembali_belum_terhubung(self):
        bid = self.berkas("123/2026", self.budi)
        self.kirim()
        self.web("admin", "admin123").post(f"/berkas/{bid}/hapus")
        (b,) = self.baris()
        self.assertIsNone(b["berkas_id"])
        self.assertEqual(len(self.berkas_di_disk()), 1)


    def test_berkas_yang_dipilih_di_hp_menang_atas_nomor_kembar(self):
        self.berkas("3/2026", self.budi)
        kedua = self.berkas("3/2026", self.budi)
        self.assertTrue(self.kirim(nomor_berkas="3/2026", berkas_id=str(kedua)).json["terhubung"])
        self.assertEqual(self.baris()[0]["berkas_id"], kedua)

    def test_berkas_pilihan_milik_orang_lain_diabaikan(self):
        lain = self.berkas("9/2026", self.siti)
        j = self.kirim(nomor_berkas="9/2026", berkas_id=str(lain))
        self.assertEqual((j.status_code, j.json["terhubung"]), (200, False))

    def test_nomor_urut_berkas_terhapus_yang_dipakai_lagi_tidak_menyesatkan(self):
        """SQLite memakai ulang id berkas terakhir yang dihapus. Foto yang masih
        membawa id lama tidak boleh masuk ke berkas baru yang kebetulan mewarisinya."""
        lama = self.berkas("10/2026", self.budi)
        self.sql("DELETE FROM berkas WHERE id=?", lama)
        if not db.postgres():
            self.assertEqual(self.berkas("20/2026", self.budi), lama)
        j = self.kirim(nomor_berkas="10/2026", berkas_id=str(lama))
        self.assertEqual((j.status_code, j.json["terhubung"]), (200, False))
        # Berkasnya dibuat ulang dengan nomor yang sama: ikut nomornya, bukan id lamanya
        baru = self.berkas("10/2026", self.budi)
        self.kirim(kunci="kunci-buat-ulang", nomor_berkas="10/2026", berkas_id=str(lama))
        self.assertEqual([b["berkas_id"] for b in self.baris()], [None, baru])

    def test_berkas_pilihan_tanpa_nomor(self):
        """HP mengirim "#0012" untuk berkas yang belum bernomor, persis seperti
        jawaban pencariannya."""
        bid = self.berkas(None, self.budi)
        self.assertTrue(self.kirim(nomor_berkas=f"#{bid:04d}", berkas_id=str(bid)).json["terhubung"])
        self.assertFalse(self.kirim(kunci="kunci-nomor-lain", nomor_berkas="77/2026",
                                    berkas_id=str(bid)).json["terhubung"])

    def test_berkas_id_bukan_angka_ditolak(self):
        self.assertEqual(self.kirim(berkas_id="abc").status_code, 400)


class Cari(DasarFoto):
    def lengkap(self, nomor, pemilik, nib=None, desa="Moutong", pemohon="Ahmad"):
        bid = self.berkas(nomor, pemilik)
        kec = self.sql("SELECT id FROM ref_kecamatan WHERE nama='Kec Cari'")
        kid = kec[0]["id"] if kec else self._sisip("INSERT INTO ref_kecamatan (nama) VALUES (?)", "Kec Cari")
        ds = self.sql("SELECT id FROM ref_desa WHERE nama=? AND kecamatan_id=?", desa, kid)
        did = ds[0]["id"] if ds else self._sisip(
            "INSERT INTO ref_desa (nama,jenis,kecamatan_id) VALUES (?,'Kelurahan',?)", desa, kid)
        self.sql("INSERT INTO bidang_tanah (berkas_id,desa_id,nib) VALUES (?,?,?)", bid, did, nib)
        self.sql("INSERT INTO pihak (berkas_id,peran,nama,urut) VALUES (?,'kuasa','Kuasanya',0)", bid)
        self.sql("INSERT INTO pihak (berkas_id,peran,nama,urut) VALUES (?,'penerima_hak',?,1)", bid, pemohon)
        return bid

    def cari(self, kata, token=None):
        return self.hp.get("/api/hp/berkas", query_string={"cari": kata},
                           headers={"Authorization": f"Bearer {token or self.token}"})

    def id_hasil(self, kata):
        return [b["id"] for b in self.cari(kata).json["berkas"]]

    def test_isi_lengkap(self):
        bid = self.lengkap("123/2026", self.budi, "30.05.02.10.00571")
        self.assertEqual(self.cari(" 123 / 2026").json, {"berkas": [{
            "id": bid, "nomor_berkas": "123/2026", "nib": "30.05.02.10.00571", "desa": "Moutong",
            "desa_jenis": "Kelurahan", "kecamatan": "Kec Cari", "pemohon": "Ahmad"}]})

    def test_cocok_lewat_nomor_tanpa_tahun_dan_nib(self):
        a = self.lengkap("123/2026", self.budi, "30.05.02.10.00571")
        b = self.lengkap("77/2026", self.budi, "00571")
        c = self.lengkap("88/2026", self.budi, "30.05.02.11.00571")
        self.assertEqual(self.id_hasil("123"), [a])
        self.assertEqual(self.id_hasil("571"), [c, b, a])
        self.assertEqual(self.id_hasil("30.05.02.10.00571"), [b, a])
        self.assertEqual(self.id_hasil("12"), [])
        self.assertEqual(self.id_hasil("  "), [])

    def test_berkas_tanpa_data_tanah_dan_nomor(self):
        bid = self.berkas(None, self.budi)
        self.sql("INSERT INTO bidang_tanah (berkas_id,nib) VALUES (?,'00009')", bid)
        (b,) = self.cari("9").json["berkas"]
        self.assertEqual((b["nomor_berkas"], b["desa"], b["kecamatan"], b["pemohon"]),
                         (f"#{bid:04d}", None, None, None))

    def test_hanya_yang_boleh_dilihat(self):
        self.lengkap("5/2026", self.siti)
        arsip = self.lengkap("5/2026", None)
        self.assertEqual(self.id_hasil("5/2026"), [arsip])

    def test_dibatasi_dua_puluh(self):
        for _ in range(22):
            self.berkas("6/2026", self.budi)
        self.assertEqual(len(self.id_hasil("6/2026")), 20)

    def test_perlu_token(self):
        j = self.cari("1", token="ngawur")
        self.assertEqual((j.status_code, j.json), (401, {"galat": "token_tidak_berlaku"}))


class Status(DasarFoto):
    def status(self, kunci, token=None):
        return self.hp.post("/api/hp/foto/status", json={"kunci": kunci},
                            headers={"Authorization": f"Bearer {token or self.token}"})

    def test_mengikuti_perubahan_di_web(self):
        fid = self.kirim(nomor_berkas="SALAH").json["id"]
        self.berkas("123/2026", self.budi)
        c = self.web()
        self.assertEqual(self.status([KUNCI]).json,
                         {"foto": [{"kunci": KUNCI, "ada": True, "terhubung": False}]})
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": "123/2026"})
        self.assertEqual(self.status([KUNCI]).json["foto"][0]["terhubung"], True)
        c.post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual(self.status([KUNCI]).json,
                         {"foto": [{"kunci": KUNCI, "ada": False, "terhubung": False}]})

    def test_foto_yang_dihapus_bisa_dikirim_lagi(self):
        fid = self.kirim().json["id"]
        self.web().post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual(self.kirim().status_code, 200)
        self.assertEqual(len(self.baris()), 1)
        self.assertTrue(self.status([KUNCI]).json["foto"][0]["ada"])

    def test_dijawab_sesuai_urutan_dan_tanpa_dobel(self):
        self.kirim()
        j = self.status(["tidak-pernah-ada", KUNCI, KUNCI]).json["foto"]
        self.assertEqual([(f["kunci"], f["ada"]) for f in j],
                         [("tidak-pernah-ada", False), (KUNCI, True)])
        self.assertEqual(self.status([]).json, {"foto": []})

    def test_perlu_token(self):
        j = self.status([KUNCI], token="ngawur")
        self.assertEqual((j.status_code, j.json), (401, {"galat": "token_tidak_berlaku"}))

    def test_permintaan_salah(self):
        kepala = {"Authorization": f"Bearer {self.token}"}
        for isi in (None, [], {}, {"kunci": "teks"}, {"kunci": [1]}, {"kunci": ["a b"]},
                    {"kunci": [f"kunci-{i:04d}" for i in range(201)]}):
            j = self.hp.post("/api/hp/foto/status", json=isi, headers=kepala)
            self.assertEqual((j.status_code, j.json), (400, {"galat": "permintaan_salah"}), isi)


class DasarGaleri(DasarFoto):
    """Berkas satu (2 foto), dua (1 foto), dan 9123 yang belum terhubung."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self._buang_wilayah)
        self._buang_wilayah()
        self.a = self._wilayah("Desa Uji Utara", "Kecamatan Uji Satu")
        self.b = self._wilayah("Desa Uji Selatan", "Kecamatan Uji Dua")
        self.satu = self.berkas_lengkap("11/2026", self.a["id"], "30050611.01328", "Ahmad")
        self.dua = self.berkas_lengkap("22/2026", self.b["id"], "00099", "Maryam")
        self.kirim(kunci="foto-satu-a", nomor_berkas="11/2026")
        self.kirim(kunci="foto-satu-b", nomor_berkas="11/2026", diambil="1797690000000")
        self.kirim(kunci="foto-dua-a", nomor_berkas="22/2026")
        self.kirim(kunci="foto-lepas-a", nomor_berkas="9123")

    def _wilayah(self, desa, kec):
        kid = self._sisip("INSERT INTO ref_kecamatan (nama) VALUES (?)", kec)
        return {"nama": desa, "kec": kec, "id": self._sisip(
            "INSERT INTO ref_desa (kecamatan_id,nama) VALUES (?,?)", kid, desa)}

    def _buang_wilayah(self):
        for kueri in ("DELETE FROM foto_hp", "DELETE FROM berkas", "DELETE FROM ref_desa WHERE nama LIKE 'Desa Uji %'",
                      "DELETE FROM ref_kecamatan WHERE nama LIKE 'Kecamatan Uji %'"):
            self.sql(kueri)

    def berkas_lengkap(self, nomor, desa_id, nib, pemohon):
        bid = self.berkas(nomor, self.budi)
        self.sql("INSERT INTO bidang_tanah (berkas_id,desa_id,nib) VALUES (?,?,?)", bid, desa_id, nib)
        self.sql("INSERT INTO pihak (berkas_id,peran,nama,urut) VALUES (?,'penerima_hak',?,0)", bid, pemohon)
        return bid


class Galeri(DasarGaleri):
    def album(self, username="budi", **tanya):
        """Alamat semua kotak di galeri, sesuai urutannya."""
        isi = self.web(username).get("/foto-hp", query_string=tanya).get_data(as_text=True)
        return [x.replace("&amp;", "&") for x in re.findall(r'class="album" href="/foto-hp\?([^"]+)"', isi)]

    def test_satu_kotak_per_berkas_yang_terbaru_di_atas(self):
        semua = self.album()
        self.assertEqual(len(semua), 3)
        self.assertEqual(semua[0], f"berkas={self.satu}")
        self.assertIn("tampil=belum&q=9123", semua)
        isi = self.web().get("/foto-hp").get_data(as_text=True)
        for teks in ("11/2026", "Ahmad", "2 foto", self.a["nama"], self.a["kec"]):
            self.assertIn(teks, isi)

    def test_dicari_lewat_berkas_pemohon_nib_dan_wilayah(self):
        for kata, bid in (("11/2026", self.satu), ("maryam", self.dua), ("01328", self.satu),
                          (self.a["nama"] + " " + self.a["kec"], self.satu), (f"{self.dua:04d}", self.dua)):
            self.assertEqual(self.album(q=kata), [f"berkas={bid}"], kata)
        self.assertEqual(self.album(q="9123"), ["tampil=belum&q=9123"])
        self.assertEqual(self.album(q="tidak ada"), [])

    def test_disaring_kecamatan_dan_desa(self):
        self.assertEqual(self.album(kec=self.a["kec"]), [f"berkas={self.satu}"])
        self.assertEqual(self.album(kec=self.b["kec"], desa=self.b["nama"]), [f"berkas={self.dua}"])
        self.assertEqual(self.album(kec=self.b["kec"], desa=self.a["nama"], q="11"), [])

    def test_halaman_satu_berkas_menyebut_nomor_yang_salah_ketik(self):
        fid = self.sql("SELECT id FROM foto_hp WHERE kunci='foto-lepas-a'")[0]["id"]
        c = self.web()
        alamat = f"/foto-hp?berkas={self.dua}"
        self.assertNotIn("Diketik di HP", c.get(alamat).get_data(as_text=True))
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": "22/2026"})
        self.assertIn("Diketik di HP: 9123", c.get(alamat).get_data(as_text=True))

    def test_mengikuti_hak_lihat(self):
        self.assertEqual(self.album("siti"), [])
        j = self.web("siti").get("/foto-hp").get_data(as_text=True)
        self.assertNotIn(self.a["nama"], j)

    def test_belum_terhubung_bisa_dicari(self):
        self.kirim(kunci="foto-lepas-b", nomor_berkas="777", catatan="Patok 100% rusak")
        c = self.web()
        isi = c.get("/foto-hp", query_string={"tampil": "belum", "q": "100%"}).get_data(as_text=True)
        self.assertIn("<b>777</b>", isi)
        self.assertNotIn("<b>9123</b>", isi)

    def test_gambar_kecil_dibuat_sekali_dan_ikut_terhapus(self):
        isi = jpeg((1600, 1200))
        fid = self.kirim(kunci="foto-besar-1", nomor_berkas="55", gambar=isi).json["id"]
        c = self.web()
        for _ in range(2):
            with c.get(f"/foto-hp/{fid}/gambar?kecil=1") as j:
                self.assertEqual((j.status_code, j.mimetype), (200, "image/jpeg"))
                with Image.open(io.BytesIO(j.get_data())) as g:
                    self.assertEqual(g.size, (foto_hp.SISI_KECIL, foto_hp.SISI_KECIL * 3 // 4))
        self.assertEqual(len(os.listdir(os.path.join(foto_hp.DIR, "kecil"))), 1)
        with c.get(f"/foto-hp/{fid}/gambar") as j:
            self.assertEqual(j.get_data(), isi)
        self.assertEqual(self.web("siti").get(f"/foto-hp/{fid}/gambar?kecil=1").status_code, 404)
        c.post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual(os.listdir(os.path.join(foto_hp.DIR, "kecil")), [])

    def test_foto_rusak_tetap_dijawab_gambar_aslinya(self):
        fid = self.kirim(kunci="foto-rusak-1", nomor_berkas="66").json["id"]
        nama = self.sql("SELECT nama_file FROM foto_hp WHERE id=?", fid)[0]["nama_file"]
        with open(foto_hp.jalur(nama), "wb") as fh:
            fh.write(b"bukan gambar")
        with self.web().get(f"/foto-hp/{fid}/gambar?kecil=1") as j:
            self.assertEqual((j.status_code, j.get_data()), (200, b"bukan gambar"))


class PilihDiBerkas(DasarGaleri):
    """Pop-up "Pilih foto dari HP" di tab Foto lapangan."""

    def id_foto(self, kunci):
        return self.sql("SELECT id FROM foto_hp WHERE kunci=?", kunci)[0]["id"]

    def pilihan(self, username="budi", **tanya):
        j = self.web(username).get("/foto-hp/pilih", query_string=tanya)
        self.assertEqual((j.status_code, j.headers.get("X-Potongan")), (200, "1"))
        isi = j.get_data(as_text=True)
        return isi, [int(x) for x in re.findall(r'data-foto-hp="(\d+)"', isi)]

    def simpan(self, bid, *foto_hp_id, c=None):
        c = c or self.web()
        tersimpan = [str(r["id"]) for r in self.sql(
            "SELECT id FROM foto_lapang WHERE berkas_id=? ORDER BY urut", bid)]
        return c.post(f"/berkas/{bid}" if bid else "/berkas/baru", data={
            "status": "draf", "jenis_kegiatan": "baru", "jenis_hak_dimohon": "HM",
            "penerima_nama": "Contoh", "foto_ada": "1", "foto_id": tersimpan,
            "foto_ket": [""] * len(tersimpan), "foto_hp": [str(x) for x in foto_hp_id]})

    def lampiran(self, bid):
        return self.sql("SELECT * FROM foto_lapang WHERE berkas_id=? ORDER BY urut", bid)

    def test_foto_berkas_ini_paling_atas(self):
        _, semua = self.pilihan(berkas=self.dua)
        self.assertEqual(len(semua), 4)
        self.assertEqual(semua[0], self.id_foto("foto-dua-a"))

    def test_bisa_dicari_dan_disaring_wilayah(self):
        dua = [self.id_foto("foto-dua-a")]
        self.assertEqual(self.pilihan(berkas=self.satu, q="maryam")[1], dua)
        self.assertEqual(self.pilihan(berkas=self.satu, kec=self.b["kec"], desa=self.b["nama"])[1], dua)
        self.assertEqual(self.pilihan(q="9123")[1], [self.id_foto("foto-lepas-a")])
        self.assertEqual(self.pilihan("siti")[1], [])

    def test_yang_sudah_dipakai_di_berkas_ini_tidak_bisa_dipilih_lagi(self):
        fid = self.id_foto("foto-dua-a")
        self.simpan(self.dua, fid)
        isi, _ = self.pilihan(berkas=self.dua)
        self.assertRegex(isi, rf'data-foto-hp="{fid}"[^>]* disabled')
        self.assertEqual(len(self.lampiran(self.dua)), 1)
        self.simpan(self.dua, fid)
        self.assertEqual(len(self.lampiran(self.dua)), 1)

    def test_belum_terhubung_ikut_terhubung_saat_disimpan(self):
        fid = self.id_foto("foto-lepas-a")
        j = self.simpan(self.satu, fid, self.id_foto("foto-satu-a"))
        self.assertIn("2 foto baru", up.unquote(j.headers["Location"]))
        f = self.sql("SELECT * FROM foto_hp WHERE id=?", fid)[0]
        lampiran = self.lampiran(self.satu)
        self.assertEqual((f["berkas_id"], f["dipakai_foto_id"]), (self.satu, lampiran[0]["id"]))
        self.assertEqual([x["keterangan"] for x in lampiran], ["Patok utara"] * 2)

    def test_foto_berkas_lain_disalin_tanpa_mengubah_asalnya(self):
        fid = self.id_foto("foto-dua-a")
        self.simpan(self.satu, fid)
        self.assertEqual(len(self.lampiran(self.satu)), 1)
        f = self.sql("SELECT * FROM foto_hp WHERE id=?", fid)[0]
        self.assertEqual((f["berkas_id"], f["dipakai_foto_id"]), (self.dua, None))

    def test_berkas_baru(self):
        j = self.simpan(None, self.id_foto("foto-lepas-a"))
        bid = int(re.search(r"/berkas/(\d+)", j.headers["Location"]).group(1))
        self.assertEqual(len(self.lampiran(bid)), 1)
        self.assertEqual(self.sql("SELECT berkas_id FROM foto_hp WHERE kunci='foto-lepas-a'")[0]["berkas_id"], bid)

    def test_foto_orang_lain_tidak_bisa_diambil(self):
        milik_siti = self.berkas("77/2026", self.siti)
        j = self.simpan(milik_siti, self.id_foto("foto-lepas-a"), self.id_foto("foto-dua-a"), c=self.web("siti"))
        self.assertIn("galat=", j.headers["Location"])
        self.assertEqual(self.sql("SELECT * FROM foto_lapang"), [])
        self.assertIsNone(self.sql("SELECT berkas_id FROM foto_hp WHERE kunci='foto-lepas-a'")[0]["berkas_id"])

    def test_tombol_di_kartu_foto_lapangan(self):
        isi = self.web().get(f"/berkas/{self.satu}").get_data(as_text=True)
        self.assertIn(f'data-pilih-hp="{self.satu}"', isi[isi.index('id="p-foto"'):])
        self.assertIn('data-pilih-hp=""', self.web().get("/berkas/baru").get_data(as_text=True))


class AksiBanyak(DasarFoto):
    def setUp(self):
        super().setUp()
        self.bid = self.berkas("123/2026", self.budi)
        self.ids = [self.kirim(kunci=f"foto-banyak-{i}").json["id"] for i in range(3)]
        self.lepas = [self.kirim(kunci=f"foto-lepas-{i}", nomor_berkas="9123").json["id"] for i in range(2)]
        self.c = self.web()

    def aksi(self, aksi, *foto, c=None, **lain):
        j = (c or self.c).post("/foto-hp/aksi", data={"aksi": aksi, "foto": list(foto), **lain})
        self.assertEqual(j.status_code, 303)
        return up.unquote_plus(j.headers["Location"])

    def terhubung(self):
        return {b["id"]: b["berkas_id"] for b in self.baris()}

    def test_pakai_beberapa_dan_yang_sudah_dipakai_dilewati(self):
        self.aksi("pakai", self.ids[0], dari=self.bid)
        pesan = self.aksi("pakai", *self.ids, dari=self.bid)
        self.assertIn(f"berkas={self.bid}", pesan)
        self.assertIn("2 foto ditambahkan", pesan)
        self.assertIn("1 foto dilewati", pesan)
        self.assertEqual(len(self.sql("SELECT * FROM foto_lapang")), 3)

    def test_lepaskan_dan_hapus_beberapa(self):
        self.aksi("pakai", self.ids[0])
        self.aksi("lepas", self.ids[0], self.ids[1])
        self.assertEqual([self.terhubung()[i] for i in self.ids], [self.bid, None, self.bid])
        self.aksi("hapus", *self.ids)
        self.assertEqual(sorted(self.terhubung()), [self.ids[0]] + self.lepas)
        self.assertEqual(len(self.berkas_di_disk()), 3)

    def test_hubungkan_beberapa_ke_satu_berkas(self):
        self.assertIn("Berkas itu tidak ditemukan", self.aksi("hubungkan", *self.lepas, berkas="999"))
        self.assertEqual([self.terhubung()[i] for i in self.lepas], [None, None])
        self.assertIn(f"berkas={self.bid}", self.aksi("hubungkan", *self.lepas, berkas="123/2026"))
        self.assertEqual(set(self.terhubung().values()), {self.bid})

    def test_milik_orang_lain_dan_nomor_asal_dilewati(self):
        self.berkas("5/2026", self.siti)
        siti = self.web("siti")
        for aksi in ("pakai", "lepas", "hapus", "hubungkan"):
            self.assertIn("5 foto dilewati", self.aksi(
                aksi, *self.ids, *self.lepas, c=siti, berkas="5/2026"))
        self.assertEqual(len(self.baris()), 5)
        self.assertEqual(self.sql("SELECT * FROM foto_lapang"), [])
        self.assertIn("1 foto dilewati", self.aksi("hapus", 99999))

    def test_tanpa_centang_atau_aksi_ngawur(self):
        self.assertIn("Centang dulu", self.aksi("hapus", dari=self.bid))
        self.assertEqual(self.c.post("/foto-hp/aksi", data={"aksi": "x", "foto": self.ids[0]}).status_code, 400)
        self.assertEqual(len(self.baris()), 5)

    def test_kembali_ke_pencarian_yang_sama(self):
        self.assertIn("tampil=belum&q=9123", self.aksi("hapus", self.lepas[0], q="9123"))

    def test_centang_hanya_di_foto_yang_bisa_diproses(self):
        self.aksi("pakai", self.ids[0])
        isi = self.c.get(f"/foto-hp?berkas={self.bid}").get_data(as_text=True)
        centang = re.findall(r'name="foto" value="(\d+)"', isi)
        self.assertEqual(sorted(map(int, centang)), self.ids[1:])
        self.assertEqual(isi.count("data-lihat-foto"), 3)


class Halaman(DasarFoto):
    def test_daftar_hanya_milik_sendiri_kecuali_admin(self):
        self.kirim(nomor_berkas="SALAH-KETIK")
        self.assertIn("SALAH-KETIK", self.web().get("/foto-hp").get_data(as_text=True))
        self.assertIn("SALAH-KETIK", self.web("admin", "admin123").get("/foto-hp").get_data(as_text=True))
        self.assertNotIn("SALAH-KETIK", self.web("siti").get("/foto-hp").get_data(as_text=True))

    def test_foto_yang_cocok_tetap_terlihat_di_menu(self):
        bid = self.berkas("123/2026", self.budi)
        self.kirim(catatan="SUDAH-COCOK")
        self.kirim(kunci="kunci-kedua-0001", nomor_berkas="SALAH", catatan="BELUM-COCOK")
        c = self.web()
        isi = c.get("/foto-hp").get_data(as_text=True)
        self.assertIn(f'href="/foto-hp?berkas={bid}"', isi)
        self.assertIn('href="/foto-hp?tampil=belum&amp;q=SALAH"', isi)
        belum = c.get("/foto-hp?tampil=belum").get_data(as_text=True)
        self.assertNotIn("SUDAH-COCOK", belum)
        self.assertIn("BELUM-COCOK", belum)
        self.assertNotIn(f"berkas={bid}", self.web("siti").get("/foto-hp").get_data(as_text=True))

    def test_halaman_berikutnya_tetap_tersaring(self):
        for i in range(3):
            self.kirim(kunci=f"kunci-halaman-{i}", nomor_berkas=f"SALAH {i}")
        with mock.patch.object(foto_hp, "PER_HALAMAN", 2), mock.patch.object(foto_hp, "PER_GALERI", 2):
            c = self.web()
            self.assertIn('href="/foto-hp?q=salah&amp;hal=2"',
                          c.get("/foto-hp?q=salah").get_data(as_text=True))
            self.assertIn('href="/foto-hp?tampil=belum&amp;hal=2"',
                          c.get("/foto-hp?tampil=belum").get_data(as_text=True))
            # Halaman di luar batas, misalnya setelah foto terakhirnya dihapus
            for alamat in ("/foto-hp?hal=9", "/foto-hp?tampil=belum&hal=9"):
                self.assertIn("SALAH", c.get(alamat).get_data(as_text=True))

    def test_isian_dari_hp_tidak_menjadi_html(self):
        self.kirim(nomor_berkas="<script>x</script>", catatan="<img src=x>")
        for alamat in ("/foto-hp", "/foto-hp?tampil=belum", '/foto-hp?q="><script>x</script>'):
            isi = self.web().get(alamat).get_data(as_text=True)
            self.assertNotIn("<script>x", isi)
            self.assertNotIn("<img src=x>", isi)

    def test_gambar_mengikuti_hak_lihat(self):
        fid = self.kirim().json["id"]
        j = self.web().get(f"/foto-hp/{fid}/gambar")
        self.assertEqual((j.status_code, j.mimetype), (200, "image/jpeg"))
        self.assertEqual(self.web("siti").get(f"/foto-hp/{fid}/gambar").status_code, 404)

    def test_gambar_foto_baru_tidak_memakai_simpanan_foto_yang_dihapus(self):
        """Nomor foto yang dihapus bisa dipakai lagi oleh foto berikutnya, sedangkan
        peramban menyimpan gambarnya sehari. Alamat keduanya harus berbeda."""
        c = self.web()

        def alamat():
            isi = c.get("/foto-hp?tampil=belum").get_data(as_text=True)
            return re.search(r'<a href="(/foto-hp/\d+/gambar[^"]*)"', isi).group(1)
        fid = self.kirim(gambar=jpeg((40, 30))).json["id"]
        lama = alamat()
        c.post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual(self.berkas_di_disk(), [])
        isi = jpeg((50, 20))
        self.kirim(kunci="foto-lain-0001", gambar=isi)
        baru = alamat()
        self.assertNotEqual(lama, baru)
        with c.get(baru) as j:
            self.assertEqual(j.get_data(), isi)

    def test_lampiran_bap_juga_tidak_memakai_simpanan_lama(self):
        bid = self.berkas("123/2026", self.budi)
        fid = self.kirim().json["id"]
        c = self.web()

        def alamat():
            c.post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
            return re.search(r'<img src="(/foto/[^"]+)"', c.get(f"/berkas/{bid}").get_data(as_text=True)).group(1)
        lama = alamat()
        k = db.sambung()
        foto.atur(k, bid, [], [])
        k.commit()
        k.close()
        baru = alamat()
        self.assertNotEqual(lama, baru)
        self.assertEqual(c.get(baru).status_code, 200)

    def test_hubungkan_lewat_web(self):
        fid = self.kirim(nomor_berkas="SALAH").json["id"]
        bid = self.berkas("123/2026", self.budi)
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": "999/2026"})
        self.assertIsNone(self.baris()[0]["berkas_id"])
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": "123/2026"})
        self.assertEqual(self.baris()[0]["berkas_id"], bid)

    def test_nomor_kembar_dipilih_lewat_id(self):
        fid = self.kirim(nomor_berkas="SALAH").json["id"]
        self.berkas("3/2026", self.budi)
        kedua = self.berkas("3/2026", self.budi)
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": "3/2026"})
        self.assertIsNone(self.baris()[0]["berkas_id"])
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": f"{kedua:04d} · 3/2026"})
        self.assertEqual(self.baris()[0]["berkas_id"], kedua)

    def test_tidak_bisa_menghubungkan_ke_berkas_orang_lain(self):
        fid = self.kirim(nomor_berkas="SALAH").json["id"]
        lain = self.berkas("5/2026", self.siti)
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "hubungkan", "foto": fid, "berkas": f"{lain:04d} · 5/2026"})
        self.assertIsNone(self.baris()[0]["berkas_id"])

    def test_foto_orang_lain_tidak_bisa_disentuh(self):
        fid = self.kirim(nomor_berkas="SALAH").json["id"]
        self.berkas("123/2026", self.siti)
        c = self.web("siti")
        for aksi in ("hubungkan", "pakai", "lepas", "hapus"):
            c.post("/foto-hp/aksi", data={"aksi": aksi, "foto": fid, "berkas": "123/2026"})
            self.assertEqual([b["berkas_id"] for b in self.baris()], [None], aksi)
        self.assertEqual(self.sql("SELECT * FROM foto_lapang"), [])

    def test_pakai_menjadi_lampiran_sekali_saja(self):
        bid = self.berkas("123/2026", self.budi)
        fid = self.kirim().json["id"]
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
        c.post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
        (f,) = self.sql("SELECT * FROM foto_lapang")
        self.assertEqual((f["berkas_id"], f["keterangan"]), (bid, "Patok utara"))
        self.assertTrue(os.path.isfile(foto.jalur(f["nama_file"])))
        # Yang sudah dipakai tidak bisa dilepas atau dihapus diam-diam
        c.post("/foto-hp/aksi", data={"aksi": "lepas", "foto": fid})
        c.post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual(self.baris()[0]["berkas_id"], bid)

    def test_dibuang_dari_lampiran_bisa_dipakai_lagi(self):
        bid = self.berkas("123/2026", self.budi)
        fid = self.kirim().json["id"]
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
        k = db.sambung()
        foto.atur(k, bid, [], [])
        k.commit()
        k.close()
        self.assertEqual(len(self.berkas_di_disk()), 1)          # foto asal dari HP tetap ada
        c.post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
        self.assertEqual(len(self.sql("SELECT * FROM foto_lapang")), 1)

    def test_pakai_tanpa_berkas_ditolak(self):
        fid = self.kirim().json["id"]
        self.web().post("/foto-hp/aksi", data={"aksi": "pakai", "foto": fid})
        self.assertEqual(self.sql("SELECT * FROM foto_lapang"), [])

    def test_lepas_lalu_hapus(self):
        self.berkas("123/2026", self.budi)
        fid = self.kirim().json["id"]
        c = self.web()
        c.post("/foto-hp/aksi", data={"aksi": "lepas", "foto": fid})
        self.assertIsNone(self.baris()[0]["berkas_id"])
        c.post("/foto-hp/aksi", data={"aksi": "hapus", "foto": fid})
        self.assertEqual((self.baris(), self.berkas_di_disk()), ([], []))

    def test_tab_foto_di_berkas_menautkan_ke_foto_hp(self):
        bid = self.berkas("123/2026", self.budi)
        c = self.web()
        self.assertNotIn(f"/foto-hp?berkas={bid}", c.get(f"/berkas/{bid}").get_data(as_text=True))
        self.kirim()
        self.assertIn(f"/foto-hp?berkas={bid}", c.get(f"/berkas/{bid}").get_data(as_text=True))
        isi = c.get(f"/foto-hp?berkas={bid}").get_data(as_text=True)
        self.assertIn("Patok utara", isi)
        self.assertEqual(self.web("siti").get(f"/foto-hp?berkas={bid}").status_code, 403)

    def test_menu_dan_masuk(self):
        self.assertIn('href="/foto-hp"', self.web().get("/berkas").get_data(as_text=True))
        self.assertEqual(self.app.test_client().get("/foto-hp").status_code, 303)


if __name__ == "__main__":
    unittest.main()
