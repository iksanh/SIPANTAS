# -*- coding: utf-8 -*-
"""Token masuk untuk aplikasi HP — terpisah dari sesi web di sesi.py.

Dipisah supaya umurnya bisa berbeda: petugas di lapangan tidak boleh terlempar
keluar tiap 12 jam seperti di web. Karena umurnya panjang, penjagaannya juga
lain: yang disimpan hanya hash tokennya, dan token mati sendiri begitu
penggunanya dinonaktifkan atau kata sandinya diganti.
"""
import datetime as dt
import hashlib
import secrets
import threading
import time

from . import db

UMUR_HARI = 30
MAKS_SALAH = 5
JEDA_DETIK = 15 * 60


def _hash(teks):
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()


def _habis():
    return (dt.datetime.now() + dt.timedelta(days=UMUR_HARI)).strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------ token
def buat(k, pengguna):
    """Token baru untuk pengguna ini. Nilainya hanya dikembalikan sekali."""
    token = secrets.token_urlsafe(32)
    k.execute("DELETE FROM token_hp WHERE kedaluwarsa < ?", (db.sekarang(),))
    k.execute("INSERT INTO token_hp (token_hash,pengguna_id,sandi_sidik,kedaluwarsa) "
              "VALUES (?,?,?,?)",
              (_hash(token), pengguna["id"], _hash(pengguna["sandi_hash"]), _habis()))
    k.commit()
    return token


def muat(k, token):
    """Pengguna pemilik token, atau None. Token yang dipakai diperpanjang."""
    if not token:
        return None
    r = k.execute(
        "SELECT p.*, t.sandi_sidik AS _sidik FROM token_hp t "
        "JOIN pengguna p ON p.id=t.pengguna_id "
        "WHERE t.token_hash=? AND t.kedaluwarsa > ? AND p.aktif=1",
        (_hash(token), db.sekarang())).fetchone()
    if not r:
        return None
    d = dict(r)
    if d.pop("_sidik") != _hash(d["sandi_hash"]):
        hapus(k, token)                       # sandinya sudah diganti
        return None
    k.execute("UPDATE token_hp SET kedaluwarsa=? WHERE token_hash=?", (_habis(), _hash(token)))
    k.commit()
    return d


def hapus(k, token):
    if token:
        k.execute("DELETE FROM token_hp WHERE token_hash=?", (_hash(token),))
        k.commit()


def cabut_semua(k, pengguna_id):
    """Keluarkan pengguna ini dari semua HP-nya. Commit di pemanggil."""
    k.execute("DELETE FROM token_hp WHERE pengguna_id=?", (pengguna_id,))


# ------------------------------------------------------------ pembatasan
# Di memori saja: aplikasinya satu proses (lihat wsgi.py). Nyala ulang
# mengosongkan hitungan, dan itu tidak apa-apa.
_kunci = threading.Lock()
_salah = {}                                   # username -> (jumlah, waktu terakhir)
jam = time.monotonic


def sisa_jeda(username):
    """Berapa detik lagi nama pengguna ini harus menunggu. 0 = boleh mencoba."""
    with _kunci:
        jumlah, waktu = _salah.get(username, (0, 0))
    if jumlah < MAKS_SALAH:
        return 0
    return max(0, int(waktu + JEDA_DETIK - jam()))


def catat_salah(username):
    kini = jam()
    with _kunci:
        for nama in [n for n, (_, w) in _salah.items() if w + JEDA_DETIK <= kini]:
            del _salah[nama]
        _salah[username] = (_salah.get(username, (0, 0))[0] + 1, kini)


def catat_berhasil(username):
    with _kunci:
        _salah.pop(username, None)


def lupakan_kegagalan():
    with _kunci:
        _salah.clear()
