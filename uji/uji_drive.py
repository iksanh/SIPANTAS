# -*- coding: utf-8 -*-
"""Uji penyimpanan foto ke Google Drive. Drive-nya tiruan di memori: tidak ada
uji di sini yang menghubungi Google."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, drive, drive_foto, drive_periksa as dp, drive_sinkron as ds  # noqa: E402
from berkas import foto_hp, jalur, konfigurasi                          # noqa: E402
from berkas.dokumen import foto, terbitkan                           # noqa: E402
from berkas.perkakas import drive_masuk, drive_sinkron as perintah   # noqa: E402
from berkas.perkakas import drive_periksa as perintah_periksa        # noqa: E402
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

    def unduh(self, fid):
        if "isi" not in self.file.get(fid, {}):
            raise drive.TidakAda(fid)
        return self.file[fid]["isi"]

    def daftar(self):
        return [{"id": i, "nama": f["nama"], "induk": f["induk"], "folder": "isi" not in f,
                 "trashed": f["trashed"],
                 "md5": hashlib.md5(f["isi"]).hexdigest() if "isi" in f else None}
                for i, f in self.file.items()]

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

    def test_pindah_ke_folder_yang_dibuang_tidak_dianggap_beres(self):
        tujuan, asal = self.isi_berkas(nib="00777"), self.isi_berkas(nib=None, nomor="9/2026")
        self.foto_bap(tujuan)
        a = self.foto_bap(asal)
        self.sinkron()
        self.d.buang(next(i for i, f in self.d.file.items() if f["nama"] == "00777 - 45-2026"))
        self.sql("UPDATE berkas SET nomor_berkas='45/2026' WHERE id=?", asal)
        self.sql("UPDATE bidang_tanah SET nib='00777' WHERE berkas_id=?", asal)
        self.assertEqual(self.sinkron().gagal, 1)
        self.sinkron()
        r = self.baris_foto(a)
        self.assertEqual(r["drive_status"], "migrated")
        self.assertFalse(self.d.info(r["drive_file_id"])["trashed"])
        self.assertEqual(len(self.d.foto()), 2)

    def test_rencana_tidak_mengubah_apa_pun(self):
        self.foto_bap(self.isi_berkas(), b"12345")
        lihat = lambda: [self.sql(f"SELECT * FROM {t}") for t in      # noqa: E731
                         ("foto_lapang", "foto_hp", "drive_folder", "drive_buang")]
        semula = lihat()
        with self.koneksi() as k:
            h = ds.rencana(k, lapor=lambda *_: None)
        self.assertEqual((h.sisa, h.bita), (1, 5))
        self.assertEqual(lihat(), semula)


class Periksa(DasarDrive):
    def periksa(self):
        with self.koneksi() as k:
            return dp.periksa(k, self.d, "AKAR")

    def masalah(self, h):
        return {label.split(" (")[0]: pesan for label, pesan in h.masalah}

    def siapkan(self):
        bid = self.isi_berkas()
        a, b = self.foto_bap(bid, b"satu"), self.foto_dari_hp(bid, isi=b"dua")
        self.sinkron()
        return a, b

    def test_semua_cocok(self):
        self.siapkan()
        h = self.periksa()
        self.assertEqual((h.total, h.cocok, h.masalah, h.lebih_drive, h.lebih_disk),
                         (2, 2, [], [], []))

    def test_belum_terunggah(self):
        a, _ = self.siapkan()
        b = self.foto_bap(self.isi_berkas(nomor="9/2026"))
        self.sql("UPDATE foto_lapang SET drive_status='gagal' WHERE id=?", a)
        h = self.periksa()
        self.assertEqual(h.cocok, 1)
        self.assertIn("belum terunggah (status gagal)", self.masalah(h)[f"foto_lapang {a}"])
        self.assertIn("belum terunggah", self.masalah(h)[f"foto_lapang {b}"][0])

    def test_isi_di_drive_beda(self):
        a, _ = self.siapkan()
        self.d.file[self.baris_foto(a)["drive_file_id"]]["isi"] = b"lain"
        self.assertEqual(self.masalah(self.periksa()),
                         {f"foto_lapang {a}": ["isi di Drive beda dengan di server"]})

    def test_file_di_server_berubah_sesudah_diunggah(self):
        a, _ = self.siapkan()
        with open(foto.jalur(self.baris_foto(a)["nama_file"]), "wb") as fh:
            fh.write(b"diganti")
        self.assertEqual(self.masalah(self.periksa()),
                         {f"foto_lapang {a}": ["isi di Drive beda dengan di server"]})

    def test_folder_di_sampah(self):
        self.siapkan()
        self.d.buang(next(i for i, f in self.d.file.items() if f["nama"] == "2026"))
        h = self.periksa()
        self.assertEqual(h.cocok, 0)
        self.assertEqual({tuple(p) for p in self.masalah(h).values()}, {("ada di Sampah Drive",)})

    def test_hilang_dari_drive(self):
        _, b = self.siapkan()
        del self.d.file[self.baris_foto(b, "foto_hp")["drive_file_id"]]
        self.assertEqual(self.masalah(self.periksa()),
                         {f"foto_hp {b}": ["tidak ada di Drive"]})

    def test_letak_beda(self):
        a, _ = self.siapkan()
        self.d.file[self.baris_foto(a)["drive_file_id"]]["nama"] = "diganti.jpg"
        pesan = self.masalah(self.periksa())[f"foto_lapang {a}"]
        self.assertEqual(len(pesan), 1)
        self.assertIn("diganti.jpg", pesan[0])

    def test_file_lokal_hilang_tetap_dicocokkan_dengan_catatan(self):
        a, _ = self.siapkan()
        os.remove(foto.jalur(self.baris_foto(a)["nama_file"]))
        self.assertEqual(self.masalah(self.periksa()),
                         {f"foto_lapang {a}": ["file di server tidak ada"]})
        self.d.file[self.baris_foto(a)["drive_file_id"]]["isi"] = b"lain"
        self.assertEqual(self.masalah(self.periksa())[f"foto_lapang {a}"],
                         ["file di server tidak ada", "isi di Drive beda dengan catatan unggahan"])

    def test_file_tanpa_pasangan(self):
        a, _ = self.siapkan()
        folder = self.d.file[self.baris_foto(a)["drive_file_id"]]["induk"]
        self.d.unggah("SISA", "kembar.jpg", folder, b"x", "image/jpeg")
        self.d.unggah("ANTRE", "dihapus.jpg", folder, b"y", "image/jpeg")
        self.d.unggah("BUANG", "dibuang.jpg", folder, b"z", "image/jpeg")
        self.d.buang("BUANG")
        self.sql("INSERT INTO drive_buang (file_id,dicatat) VALUES ('ANTRE','2026')")
        with open(os.path.join(foto.DIR_FOTO, "yatim.jpg"), "wb") as fh:
            fh.write(b"y")
        os.makedirs(os.path.join(foto_hp.DIR, "kecil"), exist_ok=True)
        with open(os.path.join(foto_hp.DIR, "kecil", "abc.jpg"), "wb") as fh:
            fh.write(b"k")
        h = self.periksa()
        self.assertEqual(h.cocok, 2)
        self.assertEqual(h.lebih_drive, ["Foto/Hak Milik/2026/00123 - 45-2026/kembar.jpg"])
        self.assertEqual(h.lebih_disk, [os.path.join(foto.DIR_FOTO, "yatim.jpg")])

    def test_tidak_mengubah_apa_pun(self):
        self.siapkan()
        lihat = lambda: [self.sql(f"SELECT * FROM {t}") for t in      # noqa: E731
                         ("foto_lapang", "foto_hp", "drive_folder", "drive_buang")]
        semula, file = lihat(), {i: dict(f) for i, f in self.d.file.items()}
        self.periksa()
        self.assertEqual((lihat(), self.d.file), (semula, file))


class BacaFoto(DasarDrive):
    def setUp(self):
        super().setUp()
        self.drive_asli = drive_foto._drive
        p = mock.patch.object(drive_foto, "_drive", return_value=self.d)
        p.start()
        self.addCleanup(p.stop)
        drive_foto._rehat_sampai = 0
        drive_foto._gangguan = False
        self.bid = self.isi_berkas()

    def terunggah(self, isi=b"asli", hapus_lokal=True, hp=False):
        tabel = "foto_hp" if hp else "foto_lapang"
        fid = self.foto_dari_hp(self.bid, isi=isi) if hp else self.foto_bap(self.bid, isi)
        self.sinkron()
        r = self.baris_foto(fid, tabel)
        if hapus_lokal:
            os.remove(ds.TABEL[tabel](r["nama_file"]))
        return r

    def test_lokal_didahulukan(self):
        r = self.terunggah(hapus_lokal=False)
        with mock.patch.object(self.d, "unduh", side_effect=AssertionError("Drive dipanggil")):
            self.assertEqual(drive_foto.isi("foto_lapang", r), b"asli")

    def test_lokal_hilang_diambil_dari_drive(self):
        for hp in (False, True):
            with self.subTest(hp=hp):
                r = self.terunggah(isi=b"isi %d" % hp, hp=hp)
                tabel = "foto_hp" if hp else "foto_lapang"
                self.assertTrue(drive_foto.ada(tabel, r))
                self.assertEqual(drive_foto.isi(tabel, r), b"isi %d" % hp)

    def test_belum_migrated_tidak_ada(self):
        r = self.baris_foto(self.foto_bap(self.bid))
        os.remove(foto.jalur(r["nama_file"]))
        self.assertFalse(drive_foto.ada("foto_lapang", r))
        with self.assertRaises(drive_foto.TidakTersedia):
            drive_foto.isi("foto_lapang", r)

    def test_md5_beda_ditolak(self):
        r = self.terunggah()
        self.d.file[r["drive_file_id"]]["isi"] = b"lain"
        with self.assertRaises(drive_foto.TidakTersedia):
            drive_foto.isi("foto_lapang", r)

    def test_hilang_dari_drive_tidak_tersedia(self):
        r = self.terunggah()
        del self.d.file[r["drive_file_id"]]
        with self.assertRaises(drive_foto.TidakTersedia):
            drive_foto.isi("foto_lapang", r)

    def test_google_mati_rehat_60_detik(self):
        r = self.terunggah()
        jam = [1000.0]
        with mock.patch.object(drive_foto.time, "monotonic", lambda: jam[0]):
            with mock.patch.object(self.d, "unduh", side_effect=drive.Berhenti("putus")) as u:
                for _ in range(2):
                    with self.assertRaises(drive_foto.TidakTersedia):
                        drive_foto.isi("foto_lapang", r)
                self.assertEqual(u.call_count, 1)
                jam[0] += 61
                with self.assertRaises(drive_foto.TidakTersedia):
                    drive_foto.isi("foto_lapang", r)
                self.assertEqual(u.call_count, 2)
            jam[0] += 61
            self.assertEqual(drive_foto.isi("foto_lapang", r), b"asli")

    def _utas_menunggu(self, n):
        """Jalankan n pemanggil isi() bersamaan; unduh() tertahan sampai dilepas."""
        masuk, lepas, kunci = [], threading.Event(), threading.Lock()
        asli = self.d.unduh

        def unduh(fid):
            with kunci:
                masuk.append(fid)
            lepas.wait(5)
            return asli(fid)

        hasil = []

        def panggil(r):
            try:
                hasil.append(drive_foto.isi("foto_lapang", r))
            except drive_foto.TidakTersedia as ex:
                hasil.append(ex)
        return unduh, panggil, masuk, lepas, hasil

    def test_paling_banyak_tiga_serentak(self):
        r = self.terunggah()
        unduh, panggil, masuk, lepas, hasil = self._utas_menunggu(5)
        with mock.patch.object(self.d, "unduh", unduh):
            utas = [threading.Thread(target=panggil, args=(r,)) for _ in range(5)]
            for u in utas:
                u.start()
            for _ in range(200):
                if len(masuk) == 3 and len(hasil) == 2:
                    break
                time.sleep(0.01)
            self.assertEqual((len(masuk), len(hasil)), (3, 2))
            self.assertTrue(all(isinstance(x, drive_foto.TidakTersedia) and x.sementara
                                for x in hasil))
            lepas.set()
            for u in utas:
                u.join(5)
        self.assertEqual(hasil[2:], [b"asli"] * 3)

    def test_sesudah_rehat_hanya_satu_yang_mencoba(self):
        r = self.terunggah()
        jam = [1000.0]
        with mock.patch.object(drive_foto.time, "monotonic", lambda: jam[0]):
            with mock.patch.object(self.d, "unduh", side_effect=drive.Berhenti("putus")), \
                    self.assertRaises(drive_foto.TidakTersedia):
                drive_foto.isi("foto_lapang", r)
            jam[0] += 61
            unduh, panggil, masuk, lepas, hasil = self._utas_menunggu(1)
            with mock.patch.object(self.d, "unduh", unduh):
                pencoba = threading.Thread(target=panggil, args=(r,))
                pencoba.start()
                for _ in range(200):
                    if masuk:
                        break
                    time.sleep(0.01)
                with self.assertRaises(drive_foto.TidakTersedia):
                    drive_foto.isi("foto_lapang", r)          # tidak ikut mencoba
                self.assertEqual(len(masuk), 1)
                lepas.set()
                pencoba.join(5)
            self.assertEqual(hasil, [b"asli"])
            self.assertEqual(drive_foto.isi("foto_lapang", r), b"asli")   # pulih penuh

    def test_setelan_kosong_tidak_tersedia(self):
        r = self.terunggah()
        with mock.patch.object(drive_foto, "_drive", self.drive_asli), \
                mock.patch.dict(os.environ, {n: "" for n in drive.SETELAN}), \
                self.assertRaises(drive_foto.TidakTersedia) as c:
            drive_foto.isi("foto_lapang", r)
        self.assertIn("setelan", str(c.exception))

    def test_foto_ada_mengikuti_aturan_yang_sama(self):
        lokal = self.baris_foto(self.foto_bap(self.bid))
        hilang = self.baris_foto(self.foto_bap(self.bid))
        os.remove(foto.jalur(hilang["nama_file"]))
        drive_saja = self.terunggah()
        for r, harap in ((lokal, True), (hilang, False), (drive_saja, True)):
            self.assertEqual((foto.ada(r), drive_foto.ada("foto_lapang", r)), (harap, harap))


class WebDrive(DasarDrive):
    """Halaman web menampilkan foto yang file lokalnya sudah tidak ada."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(drive_foto, "_drive", return_value=self.d)
        p.start()
        self.addCleanup(p.stop)
        drive_foto._rehat_sampai = 0
        self.isi = uji_foto_hp.jpeg((800, 600))

    def lepas_lokal(self, fid, tabel):
        self.sinkron()
        r = self.baris_foto(fid, tabel)
        self.assertEqual(r["drive_status"], "migrated")
        os.remove(ds.TABEL[tabel](r["nama_file"]))

    def test_foto_bap_dari_drive_dan_izin_di_depan(self):
        fid = self.foto_bap(self.isi_berkas(), self.isi)
        self.lepas_lokal(fid, "foto_lapang")
        with self.web().get(f"/foto/{fid}") as j:
            self.assertEqual((j.status_code, j.get_data()), (200, self.isi))
        with mock.patch.object(self.d, "unduh", side_effect=AssertionError("Drive dipanggil")):
            self.assertIn(self.web("siti").get(f"/foto/{fid}").status_code, (403, 404))

    def test_foto_hp_dan_gambar_kecil_dari_drive(self):
        fid = self.foto_dari_hp(isi=self.isi)
        self.lepas_lokal(fid, "foto_hp")
        c = self.web()
        with c.get(f"/foto-hp/{fid}/gambar") as j:
            self.assertEqual((j.status_code, j.get_data()), (200, self.isi))
        for _ in range(2):
            with c.get(f"/foto-hp/{fid}/gambar?kecil=1") as j:
                self.assertEqual((j.status_code, j.mimetype), (200, "image/jpeg"))
                with uji_foto_hp.Image.open(io.BytesIO(j.get_data())) as g:
                    self.assertEqual(max(g.size), foto_hp.SISI_KECIL)
        self.assertEqual(len(os.listdir(os.path.join(foto_hp.DIR, "kecil"))), 1)
        with mock.patch.object(self.d, "unduh", side_effect=AssertionError("Drive dipanggil")):
            self.assertEqual(self.web("siti").get(f"/foto-hp/{fid}/gambar").status_code, 404)

    def test_google_mati_gambar_pengganti(self):
        bap = self.foto_bap(self.isi_berkas(), self.isi)
        hp = self.foto_dari_hp(isi=self.isi)
        self.lepas_lokal(bap, "foto_lapang")
        self.lepas_lokal(hp, "foto_hp")
        c = self.web()
        with mock.patch.object(self.d, "unduh", side_effect=drive.Berhenti("putus")):
            for alamat in (f"/foto/{bap}", f"/foto-hp/{hp}/gambar", f"/foto-hp/{hp}/gambar?kecil=1"):
                with self.subTest(alamat=alamat), c.get(alamat) as j:
                    self.assertEqual((j.status_code, j.mimetype), (200, "image/svg+xml"))
                    self.assertIn("no-store", j.headers["Cache-Control"])

    def test_tidak_ada_di_mana_pun_404(self):
        bap = self.foto_bap(self.isi_berkas(), self.isi)
        hp = self.foto_dari_hp(isi=self.isi)
        os.remove(foto.jalur(self.baris_foto(bap)["nama_file"]))
        os.remove(foto_hp.jalur(self.baris_foto(hp, "foto_hp")["nama_file"]))
        c = self.web()
        for alamat in (f"/foto/{bap}", f"/foto-hp/{hp}/gambar", f"/foto-hp/{hp}/gambar?kecil=1"):
            with self.subTest(alamat=alamat):
                self.assertEqual(c.get(alamat).status_code, 404)

    def test_pakai_foto_hp_yang_hanya_ada_di_drive(self):
        bid = self.isi_berkas()
        hp = self.foto_dari_hp(bid, isi=self.isi)
        self.lepas_lokal(hp, "foto_hp")
        with self.koneksi() as k:
            galat = foto_hp.pakai(k, self.baris_foto(hp, "foto_hp"))
        self.assertIsNone(galat)
        baru = self.sql("SELECT nama_file FROM foto_lapang WHERE berkas_id=?", bid)
        self.assertEqual(len(baru), 1)
        with open(foto.jalur(baru[0]["nama_file"]), "rb") as fh:
            self.assertTrue(fh.read())


class BapDrive(DasarDrive):
    """BAP memuat foto yang file lokalnya sudah tidak ada, atau tidak dibuat sama sekali."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(drive_foto, "_drive", return_value=self.d)
        p.start()
        self.addCleanup(p.stop)
        drive_foto._rehat_sampai = 0
        self.keluaran = tempfile.mkdtemp(prefix="uji-keluaran-")
        self.addCleanup(shutil.rmtree, self.keluaran, True)
        for nama, nilai in (("DIR_KELUARAN", self.keluaran),
                            ("_kata_penyambung", lambda *a, **kw: 0)):
            p = mock.patch.object(terbitkan, nama, nilai)
            p.start()
            self.addCleanup(p.stop)
        self.bid = self.isi_berkas()
        self.foto_bap(self.bid, b"satu")
        dua = self.foto_bap(self.bid, b"dua")
        self.sinkron()
        os.remove(foto.jalur(self.baris_foto(dua)["nama_file"]))

    def rakit(self):
        self.jalur, terbaca = [], []

        def render(template, c, tujuan, foto=(), kepala_lampiran=(), pola=()):
            for jalur_foto, _ in foto:
                self.jalur.append(jalur_foto)
                with open(jalur_foto, "rb") as fh:
                    terbaca.append(fh.read())
            open(tujuan, "wb").close()

        with mock.patch.object(terbitkan.docxgen, "render", render), self.koneksi() as k:
            terbitkan.rakit(k, self.bid, "bap")
        return terbaca

    def test_bap_memuat_foto_dari_drive(self):
        self.assertEqual(self.rakit(), [b"satu", b"dua"])
        self.assertFalse(any(os.path.exists(j) for j in self.jalur))   # folder sementara dibuang

    def test_google_mati_bap_tidak_dibuat(self):
        with mock.patch.object(self.d, "unduh", side_effect=drive.Berhenti("putus")), \
                self.assertRaises(ValueError) as c:
            self.rakit()
        self.assertIn("Foto lapangan ke-2 tidak bisa diambil dari Google Drive", str(c.exception))
        self.assertEqual(os.listdir(self.keluaran), [])


try:
    from googleapiclient.http import HttpMockSequence
except ImportError:
    HttpMockSequence = None


@unittest.skipIf(HttpMockSequence is None, "paket Google belum terpasang")
class KlienGoogle(unittest.TestCase):
    def klien(self, *jawaban):
        self.http = HttpMockSequence([({"status": str(s)}, json.dumps(b)) for s, b in jawaban])
        return drive.Drive(self.http)

    def galat(self, kode, alasan=""):
        return kode, {"error": {"code": kode, "message": "x", "errors": [{"reason": alasan}]}}

    def test_galat_diterjemahkan(self):
        for kode, alasan, kelas in ((404, "notFound", drive.TidakAda), (409, "", drive.SudahAda),
                                    (401, "authError", drive.Berhenti),
                                    (403, "storageQuotaExceeded", drive.Berhenti),
                                    (403, "insufficientFilePermissions", drive.Galat)):
            with self.subTest(kode=kode, alasan=alasan), self.assertRaises(kelas) as c:
                self.klien(self.galat(kode, alasan)).info("x")
            self.assertIs(type(c.exception), kelas)

    def test_jaringan_putus_berarti_berhenti(self):
        d = self.klien()

        def putus(*_, **__):
            raise ConnectionResetError

        with mock.patch.object(self.http, "request", putus), \
                mock.patch("time.sleep"), self.assertRaises(drive.Berhenti):
            d.info("x")

    def test_unggah_membawa_id_dan_folder(self):
        self.klien((200, {"id": "F1"})).unggah("F1", "a.jpg", "INDUK", b"isi", "image/jpeg")
        badan = self.http.request_sequence[0][2]
        for potong in (b'"id": "F1"', b'"INDUK"', b"isi", b"image/jpeg"):
            self.assertIn(potong, badan)

    def test_unduh_mengembalikan_isi(self):
        self.http = HttpMockSequence([({"status": "200"}, b"isi foto")])
        self.assertEqual(drive.Drive(self.http).unduh("F1"), b"isi foto")
        self.assertIn("alt=media", self.http.request_sequence[0][0])

    def test_unduh_404_tidak_ada(self):
        with self.assertRaises(drive.TidakAda):
            self.klien(self.galat(404, "notFound")).unduh("F1")

    def test_sambung_meneruskan_batas_waktu_dan_ulang(self):
        for n in drive.SETELAN:
            self.enterContext(mock.patch.dict(os.environ, {n: "x"}))
        with mock.patch.object(drive, "dari_kredensial") as dk:
            drive.sambung(batas_waktu=15, ulang=0)
        self.assertEqual(dk.call_args.kwargs, {"batas_waktu": 15, "ulang": 0})

    def test_daftar_membaca_semua_halaman(self):
        hasil = self.klien(
            (200, {"nextPageToken": "H2", "files": [
                {"id": "D", "name": "Foto", "mimeType": drive.TIPE_FOLDER, "parents": ["AKAR"]}]}),
            (200, {"files": [{"id": "F", "name": "a.jpg", "mimeType": "image/jpeg",
                              "md5Checksum": "abc", "parents": ["D"], "trashed": True}]}),
        ).daftar()
        self.assertEqual(hasil, [
            {"id": "D", "nama": "Foto", "induk": "AKAR", "folder": True, "trashed": False,
             "md5": None},
            {"id": "F", "nama": "a.jpg", "induk": "D", "folder": False, "trashed": True,
             "md5": "abc"}])
        self.assertIn("pageToken=H2", self.http.request_sequence[1][0])

    def test_pindah_melepas_folder_lama(self):
        self.klien((200, {"parents": ["LAMA"]}), (200, {"id": "F"})).pindah("F", "b.jpg", "BARU")
        alamat = self.http.request_sequence[1][0]
        self.assertIn("addParents=BARU", alamat)
        self.assertIn("removeParents=LAMA", alamat)


class Perintah(DasarDrive):
    def setUp(self):
        super().setUp()
        for n in drive.SETELAN:
            self._env(n, "")
        self.keluar = io.StringIO()

    def _env(self, nama, nilai):
        p = mock.patch.dict(os.environ, {nama: nilai})
        p.start()
        self.addCleanup(p.stop)

    def jalan(self, *arg):
        with contextlib.redirect_stdout(self.keluar), contextlib.redirect_stderr(self.keluar):
            return perintah.main(list(arg))

    def test_dry_run_tanpa_setelan(self):
        self.foto_bap(self.isi_berkas())
        self.assertEqual(self.jalan("--dry-run"), 0)
        self.assertIn("1 foto -> Foto/Hak Milik/2026/00123 - 45-2026", self.keluar.getvalue())

    def test_tanpa_setelan_tidak_jalan(self):
        self.assertEqual(self.jalan(), 1)
        self.assertIn("DRIVE_", self.keluar.getvalue())

    def test_batch_size_negatif_ditolak(self):
        with self.assertRaises(SystemExit):
            self.jalan("--batch-size", "-1")

    def _siap(self):
        for n in drive.SETELAN:
            self._env(n, "AKAR" if n == "DRIVE_FOLDER_INDUK" else "rahasia-sekali")
        p = mock.patch.object(drive, "sambung", return_value=self.d)
        p.start()
        self.addCleanup(p.stop)

    def test_ringkasan(self):
        self._siap()
        self.foto_bap(self.isi_berkas())
        self.assertEqual(self.jalan("--batch-size", "5"), 0)
        self.assertRegex(self.keluar.getvalue(), r"sukses 1, gagal 0, .*sisa 0, total [\d.]+ GB")
        self.assertNotIn("rahasia-sekali", self.keluar.getvalue())

    def test_berhenti_melaporkan_sebabnya(self):
        self._siap()
        self.foto_bap(self.isi_berkas())
        with mock.patch.object(self.d, "unggah", side_effect=drive.Berhenti("ruang penuh")):
            self.assertEqual(self.jalan(), 1)
        self.assertIn("ruang penuh", self.keluar.getvalue())

    def test_proses_kedua_ditolak(self):
        self._siap()
        with perintah.kunci():
            self.assertEqual(self.jalan(), 1)
        self.assertEqual(self.jalan(), 0)

    # ------------------------------------------------------------ drive_periksa
    def periksa(self, *arg):
        with contextlib.redirect_stdout(self.keluar), contextlib.redirect_stderr(self.keluar):
            return perintah_periksa.main(list(arg))

    def test_periksa_tanpa_setelan_tidak_jalan(self):
        self.assertEqual(self.periksa(), 1)
        self.assertIn("DRIVE_", self.keluar.getvalue())

    def test_periksa_melaporkan_hasil(self):
        self._siap()
        a = self.foto_bap(self.isi_berkas())
        self.sinkron()
        self.assertEqual(self.periksa(), 0)
        self.assertIn("SEMUA COCOK", self.keluar.getvalue())
        self.sql("UPDATE foto_lapang SET drive_status=NULL WHERE id=?", a)
        self.keluar = io.StringIO()
        self.assertEqual(self.periksa(), 1)
        self.assertIn(f"foto_lapang {a}", self.keluar.getvalue())
        self.assertNotIn("SEMUA COCOK", self.keluar.getvalue())

    def test_periksa_berhenti_melaporkan_sebabnya(self):
        self._siap()
        with mock.patch.object(self.d, "daftar", side_effect=drive.Berhenti("token ditolak")):
            self.assertEqual(self.periksa(), 1)
        self.assertIn("token ditolak", self.keluar.getvalue())

    # ------------------------------------------------------------ drive_masuk
    def _masuk(self, hasil):
        kred = mock.Mock(client_id="CID", client_secret="SECRET", refresh_token="TOKEN")
        self.d.email = lambda: "kantor@contoh.id"
        self.file_rahasia = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        self.addCleanup(os.remove, self.file_rahasia.name)
        self.file_rahasia.close()
        with mock.patch.object(drive_masuk, "minta_izin", return_value=kred), \
                mock.patch.object(drive, "dari_kredensial", return_value=self.d), \
                contextlib.redirect_stdout(self.keluar):
            return drive_masuk.main(["--rahasia", self.file_rahasia.name, "--hasil", hasil])

    def test_masuk_menulis_setelan_tanpa_mencetaknya(self):
        self.d.file["AKAR"]["induk"] = None
        self.d.file[None] = {"nama": "My Drive", "induk": None, "trashed": False}
        hasil = os.path.join(self.dir_foto, "drive.env")
        self.assertEqual(self._masuk(hasil), 0)
        isi = konfigurasi._baca_env(hasil)
        self.assertEqual((isi["DRIVE_CLIENT_ID"], isi["DRIVE_REFRESH_TOKEN"]), ("CID", "TOKEN"))
        self.assertEqual(self.d.file[isi["DRIVE_FOLDER_INDUK"]]["nama"], "SIPANTAS")
        for rahasia in ("SECRET", "TOKEN"):
            self.assertNotIn(rahasia, self.keluar.getvalue())
        self.assertIn("kantor@contoh.id", self.keluar.getvalue())
        self._masuk(hasil)                     # login ulang memakai folder yang sama
        self.assertEqual(konfigurasi._baca_env(hasil)["DRIVE_FOLDER_INDUK"],
                         isi["DRIVE_FOLDER_INDUK"])

    def test_masuk_menolak_menulis_ke_dalam_repo(self):
        hasil = os.path.join(jalur.AKAR, "drive.env")
        self.assertEqual(self._masuk(hasil), 1)
        self.assertFalse(os.path.exists(hasil))


if __name__ == "__main__":
    unittest.main()
