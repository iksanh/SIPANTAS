# -*- coding: utf-8 -*-
"""SK kolektif: satu konsep Keputusan Pemberian Hak Milik untuk banyak bidang.

Petugas mencentang berkas di daftar, mengisi data kegiatan (Lintas Sektor,
SK CPCL, ...), lalu mengunduh satu DOCX. Nomor SK sengaja dikosongkan (konsep):
tidak mengambil nomor urut, tidak menulis ke basis data, tidak diarsipkan.
Syaratnya: semua berkas Hak Milik dan terletak di satu desa.
"""
import io
import unittest
import zipfile
import urllib.parse as up

from docx import Document
from openpyxl import load_workbook

from berkas import db
from berkas.dokumen import sk_kolektif, templat

from .dasar import teks_docx
from .uji_web import Dasar


class AlasHak(unittest.TestCase):
    """Kolom 7 lampiran: jenis surat, nomor, dan tanggal dari riwayat terakhir."""

    def r(self, uraian, bukti=""):
        return {"uraian": uraian, "dokumen_bukti": bukti}

    def test_dari_uraian_bila_bukti_kosong(self):
        self.assertEqual(sk_kolektif.alas_hak([
            self.r("Tahun 1980 dikuasai oleh Hasan"),
            self.r("Tahun 1990 diwariskan kepada Rahmat Hasan berdasarkan Surat Keterangan "
                   "Waris Nomor 3/SKW/1990 tanggal 12-05-1990;")]),
            "Surat Keterangan Waris Nomor 3/SKW/1990 tanggal 12-05-1990")

    def test_bukti_didahulukan_dan_singkatan_dibaca(self):
        self.assertEqual(sk_kolektif.alas_hak([
            self.r("Tahun 2010 dihibahkan kepada Budi berdasarkan Surat Hibah",
                   "Akta Hibah No. 12/2010 tgl. 5 Maret 2010")]),
            "Akta Hibah Nomor 12/2010 tanggal 5 Maret 2010")

    def test_tanpa_nomor(self):
        self.assertEqual(sk_kolektif.alas_hak([
            self.r("Tahun 1990 diwariskan berdasarkan Surat Keterangan Waris tanggal "
                   "12-05-1990")]),
            "Surat Keterangan Waris tanggal 12-05-1990")

    def test_yang_dipakai_riwayat_terakhir(self):
        self.assertEqual(sk_kolektif.alas_hak([
            self.r("dijual berdasarkan Akta Jual Beli Nomor 1/2000 tanggal 01-01-2000"),
            self.r("dihibahkan berdasarkan Surat Hibah Nomor 7 tanggal 02-02-2020")]),
            "Surat Hibah Nomor 7 tanggal 02-02-2020")

    def test_tak_terbaca_jadi_kosong(self):
        self.assertEqual(sk_kolektif.alas_hak([self.r("Dikuasai sejak 1970 secara turun "
                                                       "temurun")]), "")
        self.assertEqual(sk_kolektif.alas_hak([]), "")


class TanggalLahir(unittest.TestCase):
    def test_bagian_sesudah_koma(self):
        self.assertEqual(sk_kolektif.tanggal_lahir("Gorontalo, 12-05-1970"), "12-05-1970")
        self.assertEqual(sk_kolektif.tanggal_lahir("Suwawa, Kab. Bone, 1 Mei 1980"), "1 Mei 1980")
        self.assertEqual(sk_kolektif.tanggal_lahir("12-05-1970"), "12-05-1970")
        self.assertEqual(sk_kolektif.tanggal_lahir(None), "")


class Template(unittest.TestCase):
    def test_terdaftar_dan_berkasnya_ada(self):
        self.assertIn("sk_kolektif", templat.JENIS)
        dikenal, asing = templat.bandingkan(templat.penanda("sk_kolektif"),
                                            sk_kolektif.contoh())
        self.assertEqual(asing, [], "penanda template tidak dikenal konteks SK kolektif")


class KolomExcel(unittest.TestCase):
    def test_judulnya_sama_dengan_tabel_di_template(self):
        t = Document(templat.jalur("sk_kolektif")).tables[-1]
        rapi = lambda s: " ".join(s.split()).upper()
        self.assertEqual([rapi(j) for j, _, _ in sk_kolektif.KOLOM],
                         [rapi(s.text) for s in t.rows[0].cells])


class Naskah(unittest.TestCase):
    def test_rujukan_kolom_dan_jenis_hak(self):
        teks = teks_docx(templat.jalur("sk_kolektif"))
        self.assertNotIn("Hak Pakai", teks)
        # zonasi RTRW ada di kolom 12; kolom 14 nomor dan tanggal risalah
        zonasi = next(b for b in teks.splitlines() if "sesuai Zonasi" in b)
        self.assertIn("kolom 12 lampiran", zonasi)
        self.assertEqual(sk_kolektif.KOLOM[11][1], "rtrw")


class Unduh(Dasar):
    """Lewat rute web, dengan basis data kosong yang dibuat uji."""

    _urut = 0

    def desa(self, nama):
        k = db.sambung()
        try:
            r = k.execute("SELECT id FROM ref_kecamatan WHERE nama='Bulawa'").fetchone()
            kec = r["id"] if r else db.sisip_id(k, "INSERT INTO ref_kecamatan (nama) "
                                                   "VALUES ('Bulawa')")
            d = db.sisip_id(k, "INSERT INTO ref_desa (kecamatan_id,nama) VALUES (?,?)",
                            (kec, nama))
            k.commit()
            return d
        finally:
            k.close()

    def berkas(self, c, nama, desa, hak="HM"):
        Unduh._urut += 1
        n = Unduh._urut
        j = c.post("/berkas/baru", data={"status": "draf", "jenis_kegiatan": "baru",
                                         "jenis_hak_dimohon": hak, "penerima_nama": nama})
        bid = int(j.headers["Location"].split("/berkas/")[1].split("?")[0])
        k = db.sambung()
        try:
            k.execute("UPDATE pihak SET nik=?, ttl=?, pekerjaan=?, alamat=? WHERE berkas_id=?",
                      (f"750300000000000{n}", "Gorontalo, 12-05-1970", "Petani",
                       "Desa Mamungaa Timur", bid))
            k.execute("UPDATE berkas SET tanggal_permohonan=? WHERE id=?", ("2026-11-19", bid))
            k.execute(db.upsert("bidang_tanah", "berkas_id,desa_id,nomor_pbt,tanggal_pbt,nib,"
                                                "luas_pbt,penggunaan_sekarang,"
                                                "rencana_penggunaan,rtrw"),
                      (bid, desa, f"{n}/2026", "2026-11-10", f"2301000000{n}", 300 + n,
                       "Rumah tinggal", "Pemukiman", "Kawasan permukiman"))
            k.execute(db.upsert("risalah", "berkas_id,nomor,tanggal"),
                      (bid, f"{n}/2026", "2026-11-25"))
            k.execute("INSERT INTO riwayat_perolehan (berkas_id,urut,uraian,dokumen_bukti) "
                      "VALUES (?,0,?,'')",
                      (bid, f"Tahun 1990 diwariskan kepada {nama} berdasarkan Surat Keterangan "
                            f"Waris Nomor {n}/SKW tanggal 12-05-1990"))
            k.commit()
        finally:
            k.close()
        return bid

    def unduh(self, c, ids, **isian):
        data = {"id": [str(i) for i in ids], "kegiatan": "Lintas Sektor (MBR)",
                "tahun_kegiatan": "2026", "nomor_sk_cpcl": "183/SK-75.03.HP.01.02/XI/2026",
                "tanggal_sk_cpcl": "2026-11-16", "jumlah_cpcl": "71",
                "tanggal_permohonan": ""}
        data.update(isian)
        return c.post("/berkas/sk-kolektif", data=data)

    def test_dua_berkas_satu_desa_jadi_satu_docx(self):
        c = self.klien(masuk=True)
        desa = self.desa("Mamungaa Timur")
        a = self.berkas(c, "Rustam", desa)
        b = self.berkas(c, "Siti Ma'rufah", desa)
        j = self.unduh(c, [b, a])
        self.assertEqual(j.status_code, 200, j.headers.get("Location"))
        self.assertEqual(j.headers["Content-Type"], "application/zip")
        self.assertIn(up.quote("SK kolektif - Mamungaa Timur - 2 bidang.zip"),
                      j.headers["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(j.get_data())) as z:
            isi = {n.rsplit(".", 1)[1]: z.read(n) for n in z.namelist()}
        self.assertEqual(sorted(isi), ["docx", "xlsx"])
        teks = teks_docx(io.BytesIO(isi["docx"]))

        self.assertNotIn("{{", teks, "masih ada penanda yang tidak terganti")
        self.assertIn("ATAS NAMA RUSTAM, DKK ATAS TANAH SEJUMLAH 2 (DUA) BIDANG", teks)
        self.assertIn("DESA MAMUNGAA TIMUR KECAMATAN BULAWA", teks)
        self.assertIn("Rustam, dkk (2 bidang)", teks)
        self.assertIn("Lintas Sektor (MBR) Tahun 2026", teks)
        self.assertIn("183/SK-75.03.HP.01.02/XI/2026 Tanggal 16 November 2026", teks)
        self.assertIn("71 (tujuh puluh satu) bidang", teks)
        # tanggal permohonan kosong -> diambil dari berkas
        self.assertIn("tanggal 19 November 2026", teks)
        # konsep: nomor urut kosong, sisanya terisi
        self.assertIn("/HM/BPN-75.03/", teks)
        self.assertIn("ILKHAM MOODUTO, S.H", teks)
        # lampiran: urut berkas, satu baris per berkas
        self.assertLess(teks.index("RUSTAM |"), teks.index("SITI MA'RUFAH |"))
        for n, nib in ((a, "2301000000"), (b, "2301000000")):
            self.assertIn(nib, teks)
        self.assertIn("Surat Keterangan Waris Nomor", teks)
        self.assertIn("12-05-1970", teks)
        self.assertIn("Kawasan permukiman", teks)
        self.assertIn("tanggal 25 November 2026", teks)

        # Excel: isinya sama dengan lampiran di Word, kecuali luas berupa angka
        ws = load_workbook(io.BytesIO(isi["xlsx"])).active
        word = Document(io.BytesIO(isi["docx"])).tables[-1]
        self.assertEqual([s.value for s in ws[6]], list(range(1, 15)))
        self.assertEqual(ws.max_row, 8)
        for i in (0, 1):
            w = [s.text for s in word.rows[2 + i].cells]
            x = [s.value for s in ws[7 + i]]
            self.assertEqual([str(v or "") for v in x[1:]], w[1:])
            self.assertIsInstance(x[7], int)

    def test_tidak_menulis_nomor_ke_berkas(self):
        c = self.klien(masuk=True)
        desa = self.desa("Konsep")
        ids = [self.berkas(c, "Ani", desa), self.berkas(c, "Badu", desa)]
        self.assertEqual(self.unduh(c, ids).status_code, 200)
        k = db.sambung()
        try:
            self.assertIsNone(k.execute(
                f"SELECT 1 FROM sk WHERE berkas_id IN ({ids[0]},{ids[1]}) "
                f"AND COALESCE(nomor,'')<>''").fetchone())
            self.assertIsNone(k.execute(
                f"SELECT 1 FROM dokumen_terbit WHERE berkas_id IN ({ids[0]},{ids[1]})")
                .fetchone())
        finally:
            k.close()

    def galat(self, j):
        self.assertEqual(j.status_code, 303)
        lokasi = up.unquote_plus(j.headers["Location"])
        self.assertIn("galat=", lokasi)
        return lokasi

    def test_beda_desa_ditolak(self):
        c = self.klien(masuk=True)
        a = self.berkas(c, "Satu", self.desa("Alfa"))
        b = self.berkas(c, "Dua", self.desa("Beta"))
        lokasi = self.galat(self.unduh(c, [a, b]))
        self.assertIn("satu desa", lokasi)
        self.assertIn(f"{b:04d}", lokasi)

    def test_bukan_hak_milik_ditolak(self):
        c = self.klien(masuk=True)
        desa = self.desa("Gama")
        a = self.berkas(c, "Tiga", desa)
        b = self.berkas(c, "Empat", desa, hak="HP")
        lokasi = self.galat(self.unduh(c, [a, b]))
        self.assertIn("Hak Milik", lokasi)
        self.assertIn(f"{b:04d}", lokasi)

    def test_kurang_dari_dua_ditolak(self):
        c = self.klien(masuk=True)
        a = self.berkas(c, "Lima", self.desa("Delta"))
        self.assertIn("dua berkas", self.galat(self.unduh(c, [a])))

    def test_kembali_ke_daftar_yang_sama(self):
        c = self.klien(masuk=True)
        a = self.berkas(c, "Enam", self.desa("Eps"))
        j = self.unduh(c, [a], kembali="/berkas?desa=7&per=100")
        self.assertTrue(j.headers["Location"].startswith("/berkas?desa=7&per=100&galat="))
        # alamat asing tidak diikuti
        j = self.unduh(c, [a], kembali="https://contoh.test/")
        self.assertTrue(j.headers["Location"].startswith("/berkas?galat="))

    def test_petugas_tidak_boleh_memakai_berkas_orang_lain(self):
        a = self.klien(masuk=True)
        a.post("/pengguna", data={"nama": "Kol", "username": "kolektif1",
                                  "sandi": "rahasia123", "peran": "petugas"})
        p = self.app.test_client()
        p.get("/masuk")
        p.post("/masuk", data={"username": "kolektif1", "sandi": "rahasia123"})
        p.segarkan()
        desa = self.desa("Zeta")
        milik_p = self.berkas(p, "Punya Petugas", desa)
        milik_admin = self.berkas(a, "Punya Admin", desa)
        # 403 pada POST dialihkan aplikasi ke halaman asal dengan kabar galat
        j = self.unduh(p, [milik_p, milik_admin])
        self.assertEqual(j.status_code, 303)
        self.assertIn("galat=", j.headers["Location"])
        self.assertNotIn("zip", j.headers.get("Content-Type", ""))


class HalamanTemplate(Dasar):
    def test_tab_sk_kolektif_dan_penandanya_dikenal(self):
        c = self.klien(masuk=True)
        isi = c.get("/template").get_data(as_text=True)
        self.assertIn('id="t-kolektif"', isi)
        kartu = isi[isi.index('id="t-kolektif"'):isi.index('id="t-loket"')]
        self.assertIn("SK Kolektif", kartu)
        self.assertIn("penanda cocok", kartu)
        j = c.get("/template/bagian/tpl-sk_kolektif")
        self.assertEqual(j.status_code, 200)
        self.assertIn("bidang.nib", j.get_data(as_text=True))


class Daftar(Dasar):
    def test_daftar_berkas_punya_centang_dan_tombol(self):
        c = self.klien(masuk=True)
        bid = int(c.post("/berkas/baru", data={"status": "draf", "jenis_kegiatan": "baru",
                                                "jenis_hak_dimohon": "HM",
                                                "penerima_nama": "Centang"})
                  .headers["Location"].split("/berkas/")[1].split("?")[0])
        isi = c.get("/berkas").get_data(as_text=True)
        self.assertIn('<form method="post" action="/berkas/sk-kolektif"', isi)
        self.assertIn(f'name="id" value="{bid}"', isi)
        self.assertIn("data-sk-kolektif", isi)
        self.assertIn('name="nomor_sk_cpcl"', isi)

    def test_daftar_kosong_tanpa_form(self):
        a = self.klien(masuk=True)
        a.post("/pengguna", data={"nama": "Baru", "username": "kosong1",
                                  "sandi": "rahasia123", "peran": "petugas"})
        p = self.app.test_client()
        p.get("/masuk")
        p.post("/masuk", data={"username": "kosong1", "sandi": "rahasia123"})
        p.segarkan()
        isi = p.get("/berkas").get_data(as_text=True)
        self.assertIn("Belum ada berkas", isi)
        self.assertNotIn("/berkas/sk-kolektif", isi)


if __name__ == "__main__":
    unittest.main()
