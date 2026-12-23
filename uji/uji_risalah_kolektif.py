# -*- coding: utf-8 -*-
"""Risalah kolektif: satu Risalah Panitia A untuk banyak bidang satu desa.

Naskahnya merujuk nomor kolom lampiran (kolom 2 s.d. 18), jadi yang dijaga di
sini terutama kecocokan nomor kolom dengan isinya.
"""
import io
import re
import unittest
import zipfile
import urllib.parse as up

from docx import Document
from openpyxl import load_workbook

from berkas import db
from berkas.dokumen import risalah_kolektif as rk, templat

from .dasar import teks_docx
from .uji_web import Dasar


class Unsur(unittest.TestCase):
    def test_gabung_nomor(self):
        self.assertEqual(rk.gabung_nomor(["62/2024", "65/2024", "63/2024", "64/2024"]),
                         "62 s.d. 65 / 2024")
        self.assertEqual(rk.gabung_nomor(["62/2024", "64/2024", "65/2024"]),
                         "62, 64 dan 65 / 2024")
        self.assertEqual(rk.gabung_nomor(["62/2024", "62/2024"]), "62/2024")
        self.assertEqual(rk.gabung_nomor(["62/2024", ""]), "")
        self.assertEqual(rk.gabung_nomor(["62/2024", "63/2025"]), "")

    def test_kawasan_lindung(self):
        self.assertTrue(rk.kawasan_lindung("Kawasan Perlindungan Setempat"))
        self.assertTrue(rk.kawasan_lindung("Kawasan Hutan Lindung"))
        self.assertFalse(rk.kawasan_lindung("Kawasan Perlindungan Lahan Pertanian Pangan"))
        self.assertFalse(rk.kawasan_lindung(None))

    def test_jenis_tanah(self):
        self.assertEqual(rk.jenis_tanah("Pekarangan", "Kebun"), "Pekarangan")
        self.assertEqual(rk.jenis_tanah("", "Kebun jagung"), "Pertanian")
        self.assertEqual(rk.jenis_tanah("", "Rumah tinggal"), "Non Pertanian")
        self.assertEqual(rk.jenis_tanah("", "Non Pertanian"), "Non Pertanian")
        self.assertEqual(rk.jenis_tanah("", "Rumah dan kebun"), "")
        self.assertEqual(rk.jenis_tanah("", "Tanah kosong"), "")


class Template(unittest.TestCase):
    def test_penandanya_dikenal(self):
        contoh = rk.contoh()
        tanda = templat.penanda(rk.JENIS)
        self.assertEqual(templat.bandingkan(tanda, contoh)[1], [])
        for tipe, nama in tanda:           # kolom daftar juga, bukan hanya nama daftarnya
            if tipe == "*" and "._" not in nama:
                daftar, kolom = nama.split(".")
                self.assertIn(kolom, contoh[daftar][0], nama)

    def test_kolom_lampiran_sesuai_rujukan_naskah(self):
        self.assertEqual(len(rk.KOLOM), 18)
        for kolom, penanda in {2: "nama", 3: "nik", 4: "tanggal_lahir", 5: "kewarganegaraan",
                               6: "pekerjaan", 7: "alamat", 8: "perolehan", 9: "luas",
                               10: "pbt", 11: "nib", 12: "penggunaan_sekarang", 14: "letak_batas",
                               15: "jenis_tanah", 16: "rtrw", 17: "penggunaan_rekomendasi",
                               18: "hak_rekomendasi"}.items():
            self.assertEqual(rk.KOLOM[kolom - 1][1], penanda)

    def test_lampiran_teks_tidak_jadi_rumus(self):
        b = {kunci: "" for _, kunci, _ in rk.KOLOM if kunci}
        b.update(nama="=1+1", nik="7503000000000001", luas=1300)
        ws = load_workbook(io.BytesIO(rk.lampiran(
            {"nomor_risalah": "1", "tgl_risalah": "2", "bidang": [b]}))).active
        self.assertEqual((ws["B7"].value, ws["B7"].data_type), ("=1+1", "s"))
        self.assertEqual((ws["C7"].value, ws["C7"].data_type), ("7503000000000001", "s"))
        self.assertEqual((ws["I7"].value, ws["I7"].data_type), (1300, "n"))


class Unduh(Dasar):
    _urut = 0

    def siapkan(self, nama_desa):
        """(desa_id, panitia_id) baru."""
        k = db.sambung()
        try:
            r = k.execute("SELECT id FROM ref_kecamatan WHERE nama='Kabila Bone'").fetchone()
            kec = r["id"] if r else db.sisip_id(
                k, "INSERT INTO ref_kecamatan (nama) VALUES ('Kabila Bone')")
            desa = db.sisip_id(k, "INSERT INTO ref_desa (kecamatan_id,nama,nama_pejabat) "
                                  "VALUES (?,?,'Pak Kades')", (kec, nama_desa))
            pan = db.sisip_id(k, "INSERT INTO ref_panitia (nomor_sk,tanggal_sk) "
                                 "VALUES ('200/SK-UJI/2026','2026-10-01')")
            for i, (nama, jabatan, peran) in enumerate((
                    ("Ani Ketua", "Kepala Seksi Penetapan Hak dan Pendaftaran",
                     "Ketua merangkap Anggota"),
                    ("Budi Ukur", "Kepala Seksi Survei dan Pemetaan", "Anggota"),
                    ("Cici Tata", "Penata Pertanahan Pertama", "Sekretaris merangkap Anggota"))):
                k.execute("INSERT INTO ref_panitia_anggota (panitia_id,urut,nama,nip,jabatan,peran)"
                          " VALUES (?,?,?,?,?,?)", (pan, i, nama, f"1980{i}", jabatan, peran))
            k.commit()
            return desa, pan
        finally:
            k.close()

    def berkas(self, c, nama, desa, panitia, hak="HP", rtrw="Kawasan permukiman",
               rekomendasi=None):
        Unduh._urut += 1
        n = Unduh._urut
        j = c.post("/berkas/baru", data={"status": "draf", "jenis_kegiatan": "baru",
                                         "jenis_hak_dimohon": hak, "penerima_nama": nama})
        bid = int(j.headers["Location"].split("/berkas/")[1].split("?")[0])
        k = db.sambung()
        try:
            k.execute("UPDATE pihak SET nik=?, ttl=?, pekerjaan=?, alamat=? WHERE berkas_id=?",
                      (f"75030000000000{n:02d}", "Gorontalo, 12-05-1970", "Nelayan",
                       "Desa Uji", bid))
            k.execute("UPDATE berkas SET jenis_hak_rekomendasi=? WHERE id=?", (rekomendasi, bid))
            k.execute(db.upsert("bidang_tanah", "berkas_id,desa_id,nomor_pbt,tanggal_pbt,nib,"
                                                "luas_pbt,penggunaan_sekarang,rencana_penggunaan,"
                                                "rtrw,batas_utara,batas_timur,batas_selatan,"
                                                "batas_barat"),
                      (bid, desa, f"{n}/2026", "2026-11-10", f"2301{n:05d}", 1300 + n,
                       "Rumah tinggal", "Permukiman", rtrw, "Jalan Desa", "Tanah Ali",
                       "Pantai", "Tanah Badu"))
            k.execute(db.upsert("risalah", "berkas_id,nomor,tanggal,jangka_waktu_tahun"),
                      (bid, f"{n}/2026", "2026-12-02", 30))
            k.execute(db.upsert("pemeriksaan", "berkas_id,panitia_id"), (bid, panitia))
            k.execute("INSERT INTO riwayat_perolehan (berkas_id,urut,uraian,dokumen_bukti) "
                      "VALUES (?,0,'Tahun 1990 dikuasai sendiri;','')", (bid,))
            k.commit()
        finally:
            k.close()
        return bid

    def unduh(self, c, ids, **isian):
        return c.post("/berkas/risalah-kolektif", data={"id": [str(i) for i in ids], **isian})

    def dok(self, j):
        """(lembar lampiran Excel, teks risalah Word) dari ZIP unduhan."""
        self.assertEqual(j.status_code, 200, up.unquote_plus(j.headers.get("Location", "")))
        self.assertEqual(j.headers["Content-Type"], "application/zip")
        with zipfile.ZipFile(io.BytesIO(j.get_data())) as z:
            isi = {n.rsplit(".", 1)[1]: z.read(n) for n in z.namelist()}
        self.assertEqual(sorted(isi), ["docx", "xlsx"])
        self.assertEqual(len(Document(io.BytesIO(isi["docx"])).sections), 1)
        return load_workbook(io.BytesIO(isi["xlsx"])).active, teks_docx(io.BytesIO(isi["docx"]))

    def galat(self, j):
        self.assertEqual(j.status_code, 303)
        lokasi = up.unquote_plus(j.headers["Location"])
        self.assertIn("galat=", lokasi)
        return lokasi

    def test_hak_pakai_kawasan_lindung(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Modelomo")
        ids = [self.berkas(c, n, desa, pan, rtrw="Kawasan Perlindungan Setempat")
               for n in ("Fatma", "Gani")]
        j = self.unduh(c, ids)
        self.assertIn(up.quote("Risalah kolektif - Modelomo - 2 bidang.zip"),
                      j.headers["Content-Disposition"])
        ws, teks = self.dok(j)
        self.assertNotIn("{{", teks)
        self.assertIn("Fatma, dkk (2 Bidang)", teks)
        self.assertRegex(teks, r"Nomor : \d+ s\.d\. \d+ / 2026")
        self.assertIn("hari ini Rabu tanggal dua bulan Desember", teks)
        self.assertIn("200/SK-UJI/2026 Tanggal 01 Oktober 2026", teks)
        self.assertIn("Untuk memperoleh Hak Pakai atas tanah Negara yang terletak di Desa Modelomo",
                      teks)
        self.assertIn("Bahwa bidang-bidang tanah tersebut masuk dalam Kawasan Perlindungan "
                      "Setempat", teks)
        self.assertEqual(teks.count("4/SE-100.PG.01.01/II/2022"), 1)
        # panitia dan tanda tangannya, termasuk kepala desa yang tanpa NIP
        self.assertEqual(teks.count("Pak Kades"), 2)
        self.assertIn("4. Kepala Desa Modelomo", teks)
        self.assertRegex(ws["C2"].value, r"^: \d+ s\.d\. \d+ / 2026$")
        self.assertEqual([s.value for s in ws[6]], list(range(1, 19)))
        self.assertEqual(ws.max_row, 8)
        b = [s.value for s in ws[7]]
        self.assertEqual(b[1], "FATMA")
        self.assertEqual(b[4], "Indonesia")
        self.assertEqual(b[7], "Tahun 1990 dikuasai sendiri")
        self.assertIn(b[8], range(1300, 1400))
        self.assertIn("Selatan: Pantai", b[13])
        self.assertEqual(b[14], "Non Pertanian")
        self.assertEqual(b[17], "Hak Pakai selama 30 (tiga puluh) tahun")

    def test_hanya_sebagian_di_kawasan_lindung(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Sebagian")
        a = self.berkas(c, "Hana", desa, pan)
        b = self.berkas(c, "Ira", desa, pan, rtrw="Kawasan Perlindungan Setempat")
        _, teks = self.dok(self.unduh(c, [a, b]))
        self.assertIn("Bahwa bidang tanah nomor urut 2 dalam lampiran risalah ini masuk dalam "
                      "Kawasan Perlindungan Setempat", teks)

    def test_hak_milik_tanpa_kalimat_kawasan_lindung(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Milik")
        ids = [self.berkas(c, n, desa, pan, hak="HM") for n in ("Joni", "Kiki")]
        ws, teks = self.dok(self.unduh(c, ids, nomor_risalah="7 / 2027",
                                        tanggal_risalah="2027-01-04"))
        self.assertIn("Nomor : 7 / 2027", teks)
        self.assertEqual(ws["C3"].value, ": 04 Januari 2027")
        self.assertNotIn("Hak Pakai", teks)
        self.assertNotIn("berjangka waktu", teks)
        self.assertNotIn("Kawasan Lindung", teks)
        self.assertEqual(teks.count("nomor 16 Tahun 2004"), 1)
        self.assertEqual(ws["R7"].value, "Hak Milik")

    def test_dimohon_milik_direkomendasikan_pakai(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Beda")
        ids = [self.berkas(c, n, desa, pan, hak="HM", rekomendasi="HP",
                           rtrw="Kawasan Perlindungan Setempat") for n in ("Lia", "Mina")]
        _, teks = self.dok(self.unduh(c, ids))
        self.assertIn("Untuk memperoleh Hak Milik", teks)
        self.assertIn("dapat dipertimbangkan untuk diberikan Hak Pakai", teks)

    def test_rekomendasi_tidak_diperiksa(self):
        """Rekomendasi disunting di Excel, jadi tidak boleh menggagalkan unduhan."""
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Bebas")
        lindung = "Kawasan Perlindungan Setempat"
        a = self.berkas(c, "Pia", desa, pan, hak="HM", rtrw=lindung)
        b = self.berkas(c, "Qori", desa, pan, hak="HM", rtrw=lindung, rekomendasi="HGB")
        ws, teks = self.dok(self.unduh(c, [a, b]))
        self.assertEqual([ws["R7"].value, ws["R8"].value], ["Hak Milik", "Hak Guna Bangunan"])
        self.assertIn("diberikan Hak Atas Tanah sebagaimana tercantum dalam kolom 18 lampiran",
                      teks)

    def test_tidak_menulis_apa_pun(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Konsep")
        ids = [self.berkas(c, n, desa, pan) for n in ("Nia", "Oki")]
        self.dok(self.unduh(c, ids, nomor_risalah="99 / 2026"))
        k = db.sambung()
        try:
            q = f"WHERE berkas_id IN ({ids[0]},{ids[1]})"
            self.assertIsNone(k.execute(f"SELECT 1 FROM dokumen_terbit {q}").fetchone())
            self.assertIsNone(k.execute(
                f"SELECT 1 FROM risalah {q} AND nomor LIKE '99%'").fetchone())
        finally:
            k.close()

    def test_syarat(self):
        c = self.klien(masuk=True)
        desa, pan = self.siapkan("Alfa")
        desa2, pan2 = self.siapkan("Beta")
        a = self.berkas(c, "Satu", desa, pan)
        for pesan, b in (
                ("satu desa", self.berkas(c, "Dua", desa2, pan)),
                ("Susunan panitia semua berkas", self.berkas(c, "Tiga", desa, pan2)),
                ("Susunan panitia belum dipilih", self.berkas(c, "Empat", desa, None)),
                ("harus sama", self.berkas(c, "Lima", desa, pan, hak="HM")),
                ("hanya untuk Hak Milik atau Hak Pakai",
                 self.berkas(c, "Enam", desa, pan, hak="HGB"))):
            with self.subTest(pesan):
                self.assertIn(pesan, self.galat(self.unduh(c, [a, b])))
        self.assertIn("dua berkas", self.galat(self.unduh(c, [a])))

    def test_petugas_tidak_boleh_memakai_berkas_orang_lain(self):
        a = self.klien(masuk=True)
        a.post("/pengguna", data={"nama": "Ris", "username": "risalahkol",
                                  "sandi": "rahasia123", "peran": "petugas"})
        p = self.app.test_client()
        p.get("/masuk")
        p.post("/masuk", data={"username": "risalahkol", "sandi": "rahasia123"})
        p.segarkan()
        desa, pan = self.siapkan("Zeta")
        j = self.unduh(p, [self.berkas(p, "Punya P", desa, pan),
                           self.berkas(a, "Punya A", desa, pan)])
        self.assertEqual(j.status_code, 303)
        self.assertNotIn("zip", j.headers.get("Content-Type", ""))


class Halaman(Dasar):
    def test_tombol_dan_dialog_di_daftar(self):
        c = self.klien(masuk=True)
        c.post("/berkas/baru", data={"status": "draf", "jenis_kegiatan": "baru",
                                     "jenis_hak_dimohon": "HP", "penerima_nama": "Tombol"})
        isi = c.get("/berkas").get_data(as_text=True)
        self.assertIn('data-kolektif-buka="risalah"', isi)
        self.assertIn('formaction="/berkas/risalah-kolektif"', isi)
        self.assertIn('name="nomor_risalah"', isi)
        kolektif = isi[isi.index("data-sk-kolektif"):]
        ids = re.findall(r'\bid="(kol[\w-]*)"', kolektif)
        self.assertEqual(len(ids), len(set(ids)), "id ganda di dialog kolektif")

    def test_kartu_template(self):
        c = self.klien(masuk=True)
        j = c.get("/template/bagian/tpl-risalah_kolektif")
        self.assertEqual(j.status_code, 200)
        self.assertIn("ttd.nama1", j.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
