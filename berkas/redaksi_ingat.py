# -*- coding: utf-8 -*-
"""Ingatan isian yang sudah diperiksa AI, supaya tidak dikirim (dan dibayar) dua kali.

Yang disimpan hanya sidik jari isian tersamar dan saran AI-nya yang juga masih
tersamar. Nomor kodenya diseragamkan per isian, karena [NAMA_1] bisa menjadi
[NAMA_2] ketika isian lain ditambah. Sidiknya memuat versi model dan perintah:
bila salah satunya berganti, isiannya diperiksa lagi.
"""
import datetime as dt
import hashlib
import re

from . import db, redaksi_ai, samaran

SIMPAN_HARI = 180


def _seragam(teks):
    """Teks dengan kode bernomor urut dari 1 -> (teks, {kode seragam: kode semula})."""
    baru, hitung = {}, {}

    def ganti(m):
        kode = m.group()
        if kode not in baru:
            jenis = kode[1:kode.rindex("_")]
            hitung[jenis] = hitung.get(jenis, 0) + 1
            baru[kode] = f"[{jenis}_{hitung[jenis]}]"
        return baru[kode]
    hasil = re.sub(samaran.KODE, ganti, teks)
    return hasil, {b: a for a, b in baru.items()}


def _ganti(teks, peta):
    return re.sub(samaran.KODE, lambda m: peta[m.group()], teks)


def _sidik(seragam):
    return hashlib.sha256(f"{redaksi_ai.versi()}\n{seragam}".encode("utf-8")).hexdigest()


def cari(k, kiriman):
    """{nomor: hasil tersamar} untuk isian yang sudah pernah diperiksa."""
    kenal = {}
    for i, teks in enumerate(kiriman):
        if not teks.strip():
            continue
        seragam, semula = _seragam(teks)
        b = k.execute("SELECT hasil FROM redaksi_diperiksa WHERE sidik=?",
                      (_sidik(seragam),)).fetchone()
        if b:
            kenal[i] = teks if b[0] is None else _ganti(b[0], semula)
    return kenal


def simpan(k, pasangan):
    """`pasangan`: [(teks tersamar, hasil tersamar)]. Kode keduanya harus sama urutannya."""
    batas = dt.datetime.now() - dt.timedelta(days=SIMPAN_HARI)
    k.execute("DELETE FROM redaksi_diperiksa WHERE waktu < ?",
              (batas.strftime("%Y-%m-%d %H:%M:%S"),))
    sql = db.upsert("redaksi_diperiksa", "sidik,hasil,waktu", "sidik")
    for teks, hasil in pasangan:
        seragam, semula = _seragam(teks)
        balik = {a: b for b, a in semula.items()}
        k.execute(sql, (_sidik(seragam), None if hasil == teks else _ganti(hasil, balik),
                        db.sekarang()))
    k.commit()
