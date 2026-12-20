# -*- coding: utf-8 -*-
"""Uji penyimpanan foto ke Google Drive. Drive-nya tiruan di memori: tidak ada
uji di sini yang menghubungi Google."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, drive, drive_sinkron as ds, foto_hp           # noqa: E402
from berkas.dokumen import foto                                      # noqa: E402
from uji import uji_foto_hp                                          # noqa: E402

KOLOM = ("drive_file_id", "drive_status", "drive_md5", "drive_letak", "drive_waktu")


class DriveTiruan:
    """Cukup mirip Drive: ID dipesan dulu, ID yang sama ditolak, nama boleh kembar."""

    def __init__(self):
        self.file, self.n = {"AKAR": {"nama": "SIPANTAS", "induk": None, "trashed": False}}, 0
        self.rusak = False          # isi berubah di jalan
        self.saat_unggah = None     # dipanggil sesudah file sampai

    def id_baru(self):
        self.n += 1
        return f"id{self.n}"

    def _sisip(self, fid, nama, induk, **lain):
        if fid in self.file:
            raise drive.SudahAda(fid)
        if induk not in self.file:
            raise drive.TidakAda(induk)
        self.file[fid] = {"nama": nama, "induk": induk, "trashed": False, **lain}

    def buat_folder(self, fid, nama, induk):
        self._sisip(fid, nama, induk)

    def unggah(self, fid, nama, induk, isi, tipe):
        self._sisip(fid, nama, induk, isi=isi + b"x" if self.rusak else isi, tipe=tipe)
        if self.saat_unggah:
            self.saat_unggah(fid)

    def _dibuang(self, fid):
        while fid:
            if self.file[fid]["trashed"]:
                return True
            fid = self.file[fid]["induk"]
        return False

    def info(self, fid):
        if fid not in self.file:
            raise drive.TidakAda(fid)
        f = self.file[fid]
        return {"md5": hashlib.md5(f["isi"]).hexdigest() if "isi" in f else None,
                "trashed": self._dibuang(fid)}

    def pindah(self, fid, nama, induk):
        if fid not in self.file:
            raise drive.TidakAda(fid)
        self.file[fid].update(nama=nama, induk=induk)

    def buang(self, fid):
        if fid not in self.file:
            raise drive.TidakAda(fid)
        self.file[fid]["trashed"] = True

    # ---- pembantu uji
    def letak(self, fid):
        nama = []
        while fid != "AKAR":
            nama.append(self.file[fid]["nama"])
            fid = self.file[fid]["induk"]
        return "/".join(reversed(nama))

    def foto(self):
        return sorted(self.letak(i) for i, f in self.file.items()
                      if "isi" in f and not self._dibuang(i))


class DasarDrive(uji_foto_hp.DasarFoto):
    def setUp(self):
        super().setUp()
        self.sql("DELETE FROM drive_folder")
        self.sql("DELETE FROM drive_buang")
        self.d = DriveTiruan()

    def isi_berkas(self, nomor="45/2026", nib="00123", tanggal="2026-03-04"):
        bid = self.berkas(nomor, self.budi)
        self.sql("UPDATE berkas SET tanggal_permohonan=?, dibuat='2025-01-02 00:00:00' WHERE id=?",
                 tanggal, bid)
        self.sql("INSERT INTO bidang_tanah (berkas_id,nib) VALUES (?,?)", bid, nib)
        return bid

    def foto_bap(self, bid, isi=b"gambar"):
        os.makedirs(foto.DIR_FOTO, exist_ok=True)
        nama = f"{bid:04d}-{os.urandom(6).hex()}.jpg"
        with open(foto.jalur(nama), "wb") as fh:
            fh.write(isi)
        return self._sisip("INSERT INTO foto_lapang (berkas_id,nama_file) VALUES (?,?)", bid, nama)

    def foto_dari_hp(self, bid=None, nomor="45/2026", isi=b"gambar hp"):
        os.makedirs(foto_hp.DIR, exist_ok=True)
        nama = os.urandom(8).hex() + ".jpg"
        with open(foto_hp.jalur(nama), "wb") as fh:
            fh.write(isi)
        return self._sisip(
            "INSERT INTO foto_hp (kunci,pengguna_id,berkas_id,nomor_berkas,diambil,nama_file,"
            "diterima) VALUES (?,?,?,?,'2026-12-20 09:15:33',?,'2026-12-20 10:00:00')",
            nama, self.budi, bid, nomor, nama)

    def baris_foto(self, fid, tabel="foto_lapang"):
        return self.sql(f"SELECT * FROM {tabel} WHERE id=?", fid)[0]

    @contextlib.contextmanager
    def koneksi(self):
        k = db.sambung()
        try:
            yield k
            k.commit()
        finally:
            k.close()

    def sinkron(self, batas=0):
        with self.koneksi() as k:
            return ds.jalankan(k, self.d, "AKAR", batas, lapor=lambda *_: None)


class Skema(DasarDrive):
    def test_kolom_ditambahkan_tanpa_mengubah_baris_dan_aman_diulang(self):
        fid = self.foto_bap(self.isi_berkas())
        nama = self.baris_foto(fid)["nama_file"]
        for t in ("foto_lapang", "foto_hp"):
            for kol in KOLOM:
                self.sql(f"ALTER TABLE {t} DROP COLUMN {kol}")
        for _ in range(2):
            db.siapkan().close()
        with self.koneksi() as k:
            for t in ("foto_lapang", "foto_hp"):
                self.assertLessEqual(set(KOLOM), db.kolom_tabel(k, t))
        r = self.baris_foto(fid)
        self.assertEqual((r["nama_file"], r["drive_status"]), (nama, None))

    def _antre(self):
        return [r["file_id"] for r in self.sql("SELECT file_id FROM drive_buang ORDER BY file_id")]

    def test_foto_yang_dihapus_diantre_untuk_dibuang(self):
        bid = self.isi_berkas()
        a, b, c = (self.foto_bap(bid) for _ in range(3))
        h = self.foto_dari_hp(bid)
        for fid, drv in ((a, "A"), (b, "B")):
            self.sql("UPDATE foto_lapang SET drive_file_id=? WHERE id=?", drv, fid)
        self.sql("UPDATE foto_hp SET drive_file_id='H' WHERE id=?", h)
        with self.koneksi() as k:
            foto.atur(k, bid, [b, c], ["", ""])
        self.assertEqual(self._antre(), ["A"])
        with self.koneksi() as k:
            foto.hapus_semua(k, bid)               # c belum pernah diunggah
            foto_hp.hapus(k, self.baris_foto(h, "foto_hp"))
        self.assertEqual(self._antre(), ["A", "B", "H"])


class Letak(DasarDrive):
    def letak(self, fid, tabel="foto_lapang"):
        with self.koneksi() as k:
            return next(ds.letak(r) for r in ds.kandidat(k)
                        if r["id"] == fid and r["tabel"] == tabel)

    def test_foto_bap(self):
        bid = self.isi_berkas()
        fid = self.foto_bap(bid)
        self.assertEqual(self.letak(fid), ("Foto/Hak Milik/2026/00123 - 45-2026",
                                           f"BAP {bid:04d} foto {fid}.jpg"))

    def test_tanpa_nib_dan_tanpa_nomor(self):
        a, b = self.isi_berkas(nib=None), self.isi_berkas(nomor=" ", nib="")
        self.assertEqual(self.letak(self.foto_bap(a))[0], "Foto/Hak Milik/2026/Tanpa NIB - 45-2026")
        self.assertEqual(self.letak(self.foto_bap(b))[0], f"Foto/Hak Milik/2026/Tanpa NIB - {b:04d}")

    def test_tahun_memakai_tanggal_dibuat_bila_permohonan_kosong(self):
        bid = self.isi_berkas(tanggal=None)
        self.assertEqual(self.letak(self.foto_bap(bid))[0], "Foto/Hak Milik/2025/00123 - 45-2026")

    def test_foto_hp(self):
        bid = self.isi_berkas()
        a, b = self.foto_dari_hp(bid), self.foto_dari_hp()
        self.assertEqual(self.letak(a, "foto_hp"), (
            "Foto/Hak Milik/2026/00123 - 45-2026", f"HP {bid:04d} 2026-12-20 0915 foto {a}.jpg"))
        self.assertEqual(self.letak(b, "foto_hp"), (
            "Foto/Belum terhubung/2026/45-2026", f"HP 2026-12-20 0915 foto {b}.jpg"))

    def test_karakter_terlarang_tidak_membuat_tingkat_baru(self):
        bid = self.isi_berkas(nomor='1/2\\3:4\n"5"', nib="..")
        folder = self.letak(self.foto_bap(bid))[0]
        self.assertEqual(folder.count("/"), 3)
        self.assertNotRegex(folder, r'[\\:\n"]')


class Sinkron(DasarDrive):
    def test_berhasil_dan_diulang_tidak_mengunggah_lagi(self):
        bid = self.isi_berkas()
        a, b = self.foto_bap(bid, b"satu"), self.foto_dari_hp(bid, isi=b"dua!")
        h = self.sinkron()
        self.assertEqual((h.sukses, h.gagal, h.sisa, h.bita), (2, 0, 0, 8))
        r = self.baris_foto(a)
        self.assertEqual((r["drive_status"], r["drive_md5"]),
                         ("migrated", hashlib.md5(b"satu").hexdigest()))
        self.assertEqual(self.d.foto(), [
            f"Foto/Hak Milik/2026/00123 - 45-2026/BAP {bid:04d} foto {a}.jpg",
            f"Foto/Hak Milik/2026/00123 - 45-2026/HP {bid:04d} 2026-12-20 0915 foto {b}.jpg"])
        jumlah = len(self.d.file)
        self.assertEqual(self.sinkron().sukses, 0)
        self.assertEqual(len(self.d.file), jumlah)
        self.assertTrue(os.path.isfile(foto.jalur(r["nama_file"])))

    def test_md5_beda_tidak_pernah_migrated_lalu_dicoba_lagi(self):
        fid = self.foto_bap(self.isi_berkas())
        self.d.rusak = True
        self.assertEqual(self.sinkron().gagal, 1)
        self.assertEqual(self.baris_foto(fid)["drive_status"], "gagal")
        self.assertEqual(self.d.foto(), [])
        self.d.rusak = False
        self.assertEqual(self.sinkron().sukses, 1)
        self.assertEqual(len(self.d.foto()), 1)

    def test_terputus_sesudah_unggah_tidak_membuat_kembar(self):
        fid = self.foto_bap(self.isi_berkas())

        def mati(_):
            self.d.saat_unggah = None
            raise KeyboardInterrupt

        self.d.saat_unggah = mati
        with self.assertRaises(KeyboardInterrupt):
            self.sinkron()
        self.assertEqual(len(self.d.foto()), 1)
        self.assertNotEqual(self.baris_foto(fid)["drive_status"], "migrated")
        self.assertEqual(self.sinkron().sukses, 1)
        self.assertEqual(len(self.d.foto()), 1)

    def test_jaringan_putus_berhenti_tanpa_menandai_gagal(self):
        bid = self.isi_berkas()
        ids = [self.foto_bap(bid) for _ in range(3)]
        asli = self.d.unggah
        with mock.patch.object(self.d, "unggah", side_effect=drive.Berhenti("jaringan")):
            with self.assertRaises(drive.Berhenti):
                self.sinkron()
        self.assertEqual({self.baris_foto(i)["drive_status"] for i in ids}, {None})
        self.assertEqual(asli, self.d.unggah)
        self.assertEqual(self.sinkron().sukses, 3)

    def test_file_lokal_hilang_tidak_menyumbat_antrean(self):
        bid = self.isi_berkas()
        hilang, ada = self.foto_bap(bid), self.foto_bap(bid)
        os.remove(foto.jalur(self.baris_foto(hilang)["nama_file"]))
        self.assertEqual(self.sinkron(batas=1).gagal, 1)
        h = self.sinkron(batas=1)
        self.assertEqual((h.sukses, h.sisa), (1, 1))
        self.assertEqual(self.baris_foto(ada)["drive_status"], "migrated")

    def test_folder_dibuang_lewat_web_dibuat_ulang(self):
        bid = self.isi_berkas()
        self.foto_bap(bid)
        self.sinkron()
        tahun = next(i for i, f in self.d.file.items() if f["nama"] == "2026")
        for hilang_total in (False, True):
            with self.subTest(hilang_total=hilang_total):
                if hilang_total:
                    tahun = next(i for i, f in self.d.file.items()
                                 if f["nama"] == "2026" and not f["trashed"])
                    anak = [i for i, f in self.d.file.items() if f["induk"] == tahun]
                    for i in [i for i, f in self.d.file.items() if f["induk"] in anak] + anak + [tahun]:
                        del self.d.file[i]
                else:
                    self.d.buang(tahun)
                baru = self.foto_bap(bid)
                self.sinkron()
                self.sinkron()
                self.assertEqual(self.baris_foto(baru)["drive_status"], "migrated")
                self.assertEqual(sum(f["nama"] == "Hak Milik" for f in self.d.file.values()), 1)
                self.assertIn(f"foto {baru}.jpg", " ".join(self.d.foto()))

    def test_foto_dihapus_saat_diunggah_ikut_dibuang(self):
        bid = self.isi_berkas()
        self.foto_bap(bid)

        def hapus(_):
            with self.koneksi() as k:
                foto.hapus_semua(k, bid)

        self.d.saat_unggah = hapus
        self.sinkron()
        self.d.saat_unggah = None
        self.sinkron()
        self.assertEqual(self.d.foto(), [])
        self.assertEqual(self.sql("SELECT * FROM drive_buang"), [])

    def test_antrean_buang_yang_sudah_tidak_ada_dianggap_selesai(self):
        self.sql("INSERT INTO drive_buang (file_id,dicatat) VALUES ('entah','2026')")
        self.sinkron()
        self.assertEqual(self.sql("SELECT * FROM drive_buang"), [])

    def test_folder_mengikuti_perubahan_data(self):
        bid = self.isi_berkas(nib=None)
        a, lepas = self.foto_bap(bid), self.foto_dari_hp()
        self.sinkron()
        semula = self.baris_foto(a)["drive_file_id"]
        self.sql("UPDATE bidang_tanah SET nib='00777' WHERE berkas_id=?", bid)
        self.sql("UPDATE foto_hp SET berkas_id=? WHERE id=?", bid, lepas)
        h = self.sinkron()
        self.assertEqual((h.sukses, h.pindah), (0, 2))
        self.assertEqual(self.baris_foto(a)["drive_file_id"], semula)
        self.assertEqual({x.rsplit("/", 1)[0] for x in self.d.foto()},
                         {"Foto/Hak Milik/2026/00777 - 45-2026"})
        self.assertEqual(self.sinkron().pindah, 0)

    def test_rencana_tidak_mengubah_apa_pun(self):
        self.foto_bap(self.isi_berkas(), b"12345")
        lihat = lambda: [self.sql(f"SELECT * FROM {t}") for t in      # noqa: E731
                         ("foto_lapang", "foto_hp", "drive_folder", "drive_buang")]
        semula = lihat()
        with self.koneksi() as k:
            h = ds.rencana(k, lapor=lambda *_: None)
        self.assertEqual((h.sisa, h.bita), (1, 5))
        self.assertEqual(lihat(), semula)


if __name__ == "__main__":
    unittest.main()
