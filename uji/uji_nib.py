# -*- coding: utf-8 -*-
"""Uji kode NIB per desa dan pemeriksaan NIB dobel (berkas/nib.py).

    python -m unittest uji.uji_nib

Semua kode dan NIB di sini karangan.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from berkas import db, nib                                            # noqa: E402
from berkas.dokumen import konteks                                    # noqa: E402
from uji.uji_web import Dasar as DasarWeb                             # noqa: E402

A, B = "99010203", "99010204"


class UjiBentuk(unittest.TestCase):
    def test_kode(self):
        self.assertEqual(nib.kode_rapi(" 99.01.02.03 "), A)
        for salah in ("9901020", "990102030", "99.01.02.0x", "abc"):
            self.assertIsNone(nib.kode_rapi(salah), salah)
        self.assertEqual(nib.bertitik(A), "99.01.02.03")


class UjiNib(DasarWeb):
    def setUp(self):
        self.c = self.klien(masuk=True)
        self.k = db.sambung()
        self.addCleanup(self.k.close)
        for t in ("bidang_tanah", "berkas", "ref_desa_pejabat", "ref_desa", "ref_kecamatan"):
            self.k.execute(f"DELETE FROM {t}")
        kec = db.sisip_id(self.k, "INSERT INTO ref_kecamatan (nama) VALUES ('Ujikec')")
        self.desa = [db.sisip_id(self.k, "INSERT INTO ref_desa (kecamatan_id,nama,kode_bpn) "
                                         "VALUES (?,?,?)", (kec, n, kode))
                     for n, kode in (("Uji Satu", A), ("Uji Dua", None))]
        self.k.commit()

    def berkas(self, nomor, desa=0, pemilik=1):
        bid = db.sisip_id(self.k, "INSERT INTO berkas (nomor_berkas,jenis_hak_dimohon,dibuat_oleh)"
                                  " VALUES ('7/2026','HM',?)", (pemilik,))
        self.k.execute("INSERT INTO bidang_tanah (berkas_id,desa_id,nib) VALUES (?,?,?)",
                       (bid, self.desa[desa], nomor))
        self.k.commit()
        return bid

    def kembar(self, nomor, desa=0, kecuali=None):
        return [b["id"] for b in nib.kembar(self.k, nomor, self.desa[desa], kecuali)]

    # ---- dobel
    def test_dobel_di_desa_yang_sama(self):
        bid = self.berkas("99.01.02.03.00571")
        for tulis in ("9901020300571", "00571", "571", "99.01.02.03.571"):
            self.assertEqual(self.kembar(tulis), [bid], tulis)
        self.assertEqual(self.kembar("00572"), [])
        self.assertEqual(self.kembar("00571", kecuali=bid), [])

    def test_nomor_urut_sama_di_desa_lain_bukan_dobel(self):
        self.berkas("00571")
        self.assertEqual(self.kembar("00571", desa=1), [])

    def test_nib_lengkap_sama_dobel_walau_desanya_lain(self):
        bid = self.berkas("99.01.02.03.00571")
        self.assertEqual(self.kembar("9901020300571", desa=1), [bid])

    def test_nib_14_angka_harus_sama_persis(self):
        bid = self.berkas("99010000012341")
        self.assertEqual(self.kembar("99010000012341"), [bid])
        self.assertEqual(self.kembar("99010000912341"), [])

    def test_kosong_atau_baru_kodenya_bukan_dobel(self):
        self.berkas("99.01.02.03.")
        self.berkas("")
        for tulis in ("", "99.01.02.03.", None):
            self.assertEqual(self.kembar(tulis), [])

    def test_rute_cek(self):
        bid = self.berkas("99.01.02.03.00571")
        alamat = f"/berkas/nib/cek?nib=571&desa_id={self.desa[0]}"
        h = self.c.get(alamat).get_json()["kembar"]
        self.assertEqual([(x["id"], x["nomor_berkas"], x["desa"], x["boleh_buka"]) for x in h],
                         [(bid, "7/2026", "Uji Satu", True)])
        self.assertEqual(self.c.get(f"{alamat}&kecuali={bid}").get_json(), {"kembar": []})
        self.assertEqual(self.klien().get(alamat).status_code, 303)

    def test_petugas_lain_tahu_dobelnya_tanpa_bisa_membuka(self):
        self.berkas("00571")
        self.c.post("/pengguna", data={"nama": "P", "username": "petugasnib",
                                       "sandi": "rahasia123", "peran": "petugas"})
        p = self.klien()
        p.post("/masuk", data={"username": "petugasnib", "sandi": "rahasia123"})
        h = p.get(f"/berkas/nib/cek?nib=571&desa_id={self.desa[0]}").get_json()["kembar"]
        self.assertEqual([x["boleh_buka"] for x in h], [False])

    def test_pemeriksaan_berkas_memperingatkan(self):
        a, b = self.berkas("00571"), self.berkas("99.01.02.03.00571")
        pesan = [x for x in konteks.periksa(self.k, b) if "NIB" in x[1] and "#" in x[1]]
        self.assertEqual([x[0] for x in pesan], ["peringatan"])
        self.assertIn(f"#{a:04d}", pesan[0][1])

    # ---- simpan
    def test_kode_tanpa_nomor_disimpan_kosong(self):
        def simpan(nomor):
            j = self.c.post("/berkas/baru", data={
                "status": "draf", "jenis_kegiatan": "baru", "penerima_nama": "Uji",
                "desa_id": self.desa[0], "nib": nomor})
            bid = int(j.headers["Location"].split("/berkas/")[1].split("?")[0])
            return self.k.execute("SELECT nib FROM bidang_tanah WHERE berkas_id=?",
                                  (bid,)).fetchone()[0]
        self.assertIsNone(simpan("99.01.02.03."))
        self.assertEqual(simpan("99.01.02.03.00001"), "99.01.02.03.00001")
        self.assertEqual(simpan("00002"), "00002")

    def test_formulir_membawa_kode(self):
        isi = self.c.get("/berkas/baru").get_data(as_text=True)
        self.assertIn(f'"kode_nib": "{A}"', isi)
        self.assertIn("data-nib-pesan", isi)

    # ---- halaman kode
    def test_usulan_dari_nib_yang_ada(self):
        self.berkas("99.01.02.04.00001", desa=1)
        self.berkas("9901020400002", desa=1)
        self.berkas("00003", desa=1)
        self.assertEqual(nib.usulan(self.k), {self.desa[1]: (B, 2)})
        isi = self.c.get("/referensi/kode-nib").get_data(as_text=True)
        self.assertIn("99.01.02.04", isi)
        self.berkas("99.01.02.05.00009", desa=1)            # tidak sepakat: tidak diusulkan
        self.assertEqual(nib.usulan(self.k), {})

    def test_usulan_tidak_memakai_kode_desa_lain(self):
        self.berkas("99.01.02.03.00001", desa=1)
        self.assertEqual(nib.usulan(self.k), {})

    def kode(self):
        return [r[0] for r in self.k.execute("SELECT kode_bpn FROM ref_desa ORDER BY id")]

    def test_simpan_kode(self):
        satu, dua = (f"kode_{i}" for i in self.desa)
        self.c.post("/referensi/kode-nib", data={satu: "99.01.02.03", dua: "99.01.02.04"})
        self.assertEqual(self.kode(), [A, B])
        j = self.c.post("/referensi/kode-nib", data={satu: "", dua: "123"})
        self.assertEqual(self.kode(), [None, B])            # yang salah tidak menimpa
        self.assertIn("Uji%20Dua", j.headers["Location"])

    def test_kode_kembar_ditolak(self):
        satu, dua = (f"kode_{i}" for i in self.desa)
        j = self.c.post("/referensi/kode-nib", data={satu: A, dua: A})
        self.assertEqual(self.kode(), [A, None])
        self.assertIn("galat=", j.headers["Location"])

    def test_kode_khusus_admin(self):
        self.c.post("/pengguna", data={"nama": "P", "username": "petugaskode",
                                       "sandi": "rahasia123", "peran": "petugas"})
        p = self.klien()
        p.post("/masuk", data={"username": "petugaskode", "sandi": "rahasia123"})
        p.segarkan()
        self.assertEqual(p.get("/referensi/kode-nib").status_code, 403)
        j = p.post("/referensi/kode-nib", data={f"kode_{self.desa[0]}": B})
        self.assertIn("hanya%20untuk%20admin", j.headers["Location"])
        self.assertEqual(self.kode(), [A, None])


if __name__ == "__main__":
    unittest.main()
