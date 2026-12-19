# -*- coding: utf-8 -*-
"""Jalur untuk aplikasi HP (SIPANTAS Mobile). Semua jawabannya JSON.

Tidak memakai kuki sama sekali, jadi tidak butuh token CSRF: peramban tidak
pernah mengirim kepala Authorization sendiri ke alamat ini. Karena itu pula
aplikasi.py melewatkan penjagaan sesi web untuk blueprint ini, dan tiap rute
di sini WAJIB memeriksa tokennya sendiri lewat _token_dari_kepala().
"""
from flask import Blueprint, g, jsonify, request

from .. import db, token_hp

bp = Blueprint("hp", __name__, url_prefix="/api/hp")

# Isian masuk hanya dua kata; selebihnya bukan dari aplikasi kita.
MAKS_ISIAN = 4096

# Dicocokkan saat nama penggunanya tidak ada, supaya lama jawabannya sama dan
# tidak membocorkan nama mana yang terdaftar.
_HASH_BOHONGAN = db.hash_sandi("bukan sandi siapa pun")


def _galat(kode, status, **lain):
    return jsonify(galat=kode, **lain), status


def _token_dari_kepala():
    jenis, _, token = request.headers.get("Authorization", "").partition(" ")
    return token.strip() if jenis.lower() == "bearer" else ""


def _bentuk(p):
    return {"id": p["id"], "nama": p["nama"], "username": p["username"], "peran": p["peran"]}


@bp.post("/masuk")
def masuk():
    if request.content_length is None or request.content_length > MAKS_ISIAN:
        return _galat("permintaan_salah", 400)
    isi = request.get_json(silent=True)
    un = isi.get("username") if isinstance(isi, dict) else None
    sandi = isi.get("sandi") if isinstance(isi, dict) else None
    if not (isinstance(un, str) and isinstance(sandi, str)):
        return _galat("permintaan_salah", 400)
    un = un.strip()

    tunggu = token_hp.sisa_jeda(un)
    if tunggu:
        return _galat("dijeda", 429, tunggu_detik=tunggu)

    r = g.k.execute("SELECT * FROM pengguna WHERE username=? AND aktif=1", (un,)).fetchone()
    cocok = db.cek_sandi(sandi, r["sandi_hash"] if r else _HASH_BOHONGAN)
    if not r or not cocok:
        token_hp.catat_salah(un)
        return _galat("sandi_salah", 401)
    token_hp.catat_berhasil(un)
    return jsonify(token=token_hp.buat(g.k, r), pengguna=_bentuk(r))


@bp.get("/akun")
def akun():
    p = token_hp.muat(g.k, _token_dari_kepala())
    if not p:
        return _galat("token_tidak_berlaku", 401)
    return jsonify(pengguna=_bentuk(p))


@bp.post("/keluar")
def keluar():
    token_hp.hapus(g.k, _token_dari_kepala())
    return jsonify(ok=True)
