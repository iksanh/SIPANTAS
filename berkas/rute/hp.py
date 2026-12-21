# -*- coding: utf-8 -*-
"""Jalur untuk aplikasi HP (SIPANTAS Mobile). Semua jawabannya JSON.

Tidak memakai kuki sama sekali, jadi tidak butuh token CSRF: peramban tidak
pernah mengirim kepala Authorization sendiri ke alamat ini. Karena itu pula
aplikasi.py melewatkan penjagaan sesi web untuk blueprint ini, dan tiap rute
di sini WAJIB memeriksa tokennya sendiri lewat _token_dari_kepala().
"""
import math
import re

from flask import Blueprint, Response, g, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from .. import db, foto_hp, izin, koreksi, token_hp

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


@bp.get("/berkas")
def cari_berkas():
    """Mencari berkas lewat nomor atau NIB, untuk mengisi data foto di HP."""
    p = token_hp.muat(g.k, _token_dari_kepala())
    if not p:
        return _galat("token_tidak_berlaku", 401)
    return jsonify(berkas=foto_hp.cari(g.k, p, (request.args.get("cari") or "")[:200]))


@bp.get("/wilayah")
def wilayah():
    """Semua desa/kelurahan, untuk disimpan di HP dan dipilih tanpa internet."""
    if not token_hp.muat(g.k, _token_dari_kepala()):
        return _galat("token_tidak_berlaku", 401)
    baris = g.k.execute("SELECT d.id, d.nama, d.jenis, c.nama AS kecamatan FROM ref_desa d "
                        "JOIN ref_kecamatan c ON c.id=d.kecamatan_id ORDER BY c.nama, d.nama, d.id")
    return jsonify(desa=[dict(r) for r in baris])


# ------------------------------------------------------------------ foto
POLA_KUNCI = re.compile(r"[A-Za-z0-9-]{8,64}")
MAKS_KUNCI = 200                                # sekali tanya status
MAKS_ISIAN_STATUS = 16 * 1024


def _angka(nama, bawah, atas):
    """Isian angka, None kalau kosong. ValueError kalau bukan angka wajar."""
    teks = request.form.get(nama)
    if teks is None or not teks.strip():
        return None
    n = float(teks)
    if not (math.isfinite(n) and bawah <= n <= atas):
        raise ValueError(nama)
    return n


def _isian_foto():
    f = request.form
    data = {"kunci": f.get("kunci") or "",
            "nomor_berkas": (f.get("nomor_berkas") or "").strip(),
            "catatan": (f.get("catatan") or "").strip() or None,
            "diambil": foto_hp.waktu(f.get("diambil")),
            "lat": _angka("lat", -90, 90), "lon": _angka("lon", -180, 180),
            "akurasi": _angka("akurasi", 0, 1e7),
            "berkas_id": int(f.get("berkas_id") or 0)}
    if not (POLA_KUNCI.fullmatch(data["kunci"]) and 0 < len(data["nomor_berkas"]) <= 200
            and len(data["catatan"] or "") <= 4000
            and (data["lat"] is None) == (data["lon"] is None) and "foto" in request.files):
        raise ValueError("isian")
    return data


@bp.post("/foto/status")
def status_foto():
    """Apakah foto yang pernah dikirim masih ada, dan sudah terhubung ke berkas."""
    if not token_hp.muat(g.k, _token_dari_kepala()):
        return _galat("token_tidak_berlaku", 401)
    if request.content_length is None or request.content_length > MAKS_ISIAN_STATUS:
        return _galat("permintaan_salah", 400)
    isi = request.get_json(silent=True)
    kunci = isi.get("kunci") if isinstance(isi, dict) else None
    if not (isinstance(kunci, list) and len(kunci) <= MAKS_KUNCI
            and all(isinstance(n, str) and POLA_KUNCI.fullmatch(n) for n in kunci)):
        return _galat("permintaan_salah", 400)
    return jsonify(foto=foto_hp.status(g.k, kunci))


@bp.get("/tinjau")
def tinjau():
    """Berkas bertanda Tinjau lapang, untuk semua petugas yang masuk."""
    p = token_hp.muat(g.k, _token_dari_kepala())
    if not p:
        return _galat("token_tidak_berlaku", 401)
    from ..dokumen import foto as foto_lapang
    return jsonify(berkas=foto_hp.daftar_tinjau(g.k), minimal=foto_lapang.MINIMAL)


@bp.post("/foto")
def kirim_foto():
    """Satu foto per permintaan. Aman diulang: lihat foto_hp.simpan()."""
    p = token_hp.muat(g.k, _token_dari_kepala())
    if not p:
        return _galat("token_tidak_berlaku", 401)
    request.max_content_length = foto_hp.MAKS_KIRIMAN
    try:
        data = _isian_foto()
        isi = request.files["foto"].read()
    except RequestEntityTooLarge:
        return _galat("terlalu_besar", 413)
    except ValueError:
        return _galat("permintaan_salah", 400)
    if not foto_hp.jpeg_utuh(isi):
        return _galat("foto_rusak", 400)
    r = foto_hp.simpan(g.k, p, data, isi)
    return jsonify(id=r["id"], terhubung=r["berkas_id"] is not None)


# ------------------------------------------------------------ koreksi Koorsub
# Dokumen yang ditandai Siap koreksi di web (berkas/koreksi.py). Hanya Koorsub,
# dan admin yang menggantikannya. PDF-nya berisi data pemohon: tidak disinggah.
_KODE_STATUS = {"permintaan_salah": 400, "pdf_rusak": 400, "terlalu_besar": 413, "tidak_ada": 404,
                "sudah_diperiksa": 409, "dibatalkan": 409}
_KOLOM_DAFTAR = ("id", "berkas_id", "nomor_berkas", "nama_pemohon", "jenis", "putaran", "dibuat_pada")


def _koorsub():
    """(pengguna, None) atau (None, jawaban galat)."""
    p = token_hp.muat(g.k, _token_dari_kepala())
    if not p:
        return None, _galat("token_tidak_berlaku", 401)
    if not izin.koorsub(p):
        return None, _galat("bukan_koorsub", 403)
    return p, None


@bp.get("/koreksi")
def daftar_koreksi():
    p, galat = _koorsub()
    if galat:
        return galat
    return jsonify(koreksi=[{x: r[x] for x in _KOLOM_DAFTAR} for r in koreksi.menunggu(g.k)])


@bp.get("/koreksi/<int:kid>/pdf")
def pdf_koreksi(kid):
    p, galat = _koorsub()
    if galat:
        return galat
    r = koreksi.muat(g.k, kid)
    if r is None:
        return _galat("tidak_ada", 404)
    try:
        with open(koreksi.jalur(r["file_pdf"]), "rb") as fh:
            isi = fh.read()
    except OSError:
        return _galat("tidak_ada", 404)
    return Response(isi, 200, {"Content-Type": "application/pdf", "Cache-Control": "no-store"})


@bp.post("/koreksi/<int:kid>")
def jawab_koreksi(kid):
    """hasil (setuju|perbaikan), komentar, dan file `koreksi` (PDF bercoretan).
    Aman diulang WorkManager: lihat koreksi.jawab()."""
    p, galat = _koorsub()
    if galat:
        return galat
    request.max_content_length = koreksi.MAKS_PDF + MAKS_ISIAN
    try:
        hasil = request.form.get("hasil", "")
        komentar = request.form.get("komentar", "")
        berkas = request.files.get("koreksi")
        isi = berkas.read() if berkas else None
    except RequestEntityTooLarge:
        return _galat("terlalu_besar", 413)
    try:
        r = koreksi.jawab(g.k, kid, p["id"], hasil, komentar, isi)
    except ValueError as ex:
        kode = str(ex)
        return _galat(kode, _KODE_STATUS.get(kode, 400))
    return jsonify(id=r["id"], status=r["status"])
