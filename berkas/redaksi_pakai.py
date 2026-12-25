# -*- coding: utf-8 -*-
"""Catatan pemakaian "Periksa redaksi (AI)" untuk menu Pengaturan.

Hanya angka: waktu, petugas, jumlah isian, token, perkiraan biaya, dan jenis
galat. Isi teksnya tidak pernah dicatat.
"""
from . import db, redaksi_ai


def catat(k, pengguna_id, isian, hemat, token, galat=None):
    k.execute("INSERT INTO redaksi_pemakaian "
              "(waktu,pengguna_id,isian,hemat,masuk,keluar,biaya,galat) VALUES (?,?,?,?,?,?,?,?)",
              (db.sekarang(), pengguna_id, isian, hemat, token["masuk"], token["keluar"],
               redaksi_ai.biaya(token), galat))
    k.commit()


def ringkas(k):
    """{"sejak", "baris": [hari ini, bulan ini, total]}, atau None bila belum ada."""
    sejak = k.execute("SELECT MIN(waktu) FROM redaksi_pemakaian").fetchone()[0]
    if not sejak:
        return None
    kini = db.sekarang()
    baris = []
    for nama, mulai in (("Hari ini", kini[:10]), ("Bulan ini", kini[:7]), ("Total", "")):
        b = k.execute(
            "SELECT SUM(CASE WHEN isian > 0 THEN 1 ELSE 0 END),"
            " SUM(CASE WHEN galat IS NOT NULL THEN 1 ELSE 0 END),"
            " SUM(isian), SUM(hemat), SUM(masuk), SUM(keluar), SUM(biaya),"
            " SUM(CASE WHEN biaya IS NULL THEN 1 ELSE 0 END)"
            " FROM redaksi_pemakaian WHERE waktu >= ?", (mulai,)).fetchone()
        angka = [b[i] or 0 for i in range(8)]
        baris.append(dict(zip(("kirim", "gagal", "isian", "hemat", "masuk", "keluar",
                               "biaya", "tanpa_harga"), angka), nama=nama))
    return {"sejak": sejak[:10], "baris": baris}
