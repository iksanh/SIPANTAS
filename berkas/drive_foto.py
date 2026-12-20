# -*- coding: utf-8 -*-
"""Satu-satunya pintu membaca isi foto lapangan.

File di disk dipakai bila masih ada. Selain itu foto diambil dari Google Drive,
dan hanya dipakai bila MD5-nya sama dengan yang dicocokkan saat diunggah.

Pembaca di sini melayani halaman web, jadi Google yang terganggu tidak boleh
menahan utas waitress: batas waktunya pendek, tanpa ulangan, dan sesudah gagal
Drive tidak dihubungi lagi selama REHAT detik.
"""
import hashlib
import os
import threading
import time

from . import drive, foto_hp
from .dokumen import foto

BERES = "migrated"
BATAS_WAKTU = 15     # detik
REHAT = 60           # detik

# Ditampilkan di tempat foto saat Google terganggu. Tidak boleh disimpan peramban.
PENGGANTI = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="360" viewBox="0 0 480 360">'
    '<rect width="480" height="360" fill="#eceff1"/>'
    '<text x="240" y="172" font-family="sans-serif" font-size="20" fill="#455a64" '
    'text-anchor="middle">Foto sedang tidak bisa diambil</text>'
    '<text x="240" y="202" font-family="sans-serif" font-size="16" fill="#607d8b" '
    'text-anchor="middle">Muat ulang halaman sebentar lagi</text></svg>').encode()
TIPE_PENGGANTI = "image/svg+xml"

SERENTAK = 3          # pengambilan dari Drive sekaligus; utas waitress lain tetap bebas

_utas = threading.local()     # objek Drive tidak aman dipakai bersama antar-utas
_jatah = threading.BoundedSemaphore(SERENTAK)
_kunci = threading.Lock()
_rehat_sampai = 0.0
_gangguan = False             # gagal terakhir belum disusul keberhasilan


class TidakTersedia(Exception):
    """Foto tidak bisa diambil. `sementara` benar bila sebabnya gangguan Google,
    jadi layak dicoba lagi nanti. Pesannya boleh dibaca petugas."""

    def __init__(self, pesan, sementara=False):
        super().__init__(pesan)
        self.sementara = sementara


def _nilai(r, kolom):
    try:
        return r[kolom]
    except (KeyError, IndexError):
        return None


def _jalur(tabel, r):
    # foto_hp dicari saat dipanggil: modul itu juga memakai modul ini.
    jalur = foto.jalur if tabel == "foto_lapang" else foto_hp.jalur
    return jalur(_nilai(r, "nama_file"))


def _di_drive(r):
    return _nilai(r, "drive_status") == BERES and bool(_nilai(r, "drive_file_id"))


def ada(tabel, r):
    """Foto bisa ditampilkan: filenya di disk, atau sudah terverifikasi di Drive."""
    return _di_drive(r) or (bool(_nilai(r, "nama_file")) and os.path.isfile(_jalur(tabel, r)))


def _drive():
    if not drive.aktif():
        raise TidakTersedia("setelan Google Drive di server belum lengkap")
    d = getattr(_utas, "d", None)
    if d is None:
        d = _utas.d = drive.sambung(batas_waktu=BATAS_WAKTU, ulang=0)
    return d


def _boleh_mencoba():
    """Selama rehat tidak ada yang menghubungi Google. Sesudah rehat, hanya satu
    utas yang mencoba; yang lain menunggu hasilnya selama BATAS_WAKTU."""
    global _rehat_sampai
    with _kunci:
        kini = time.monotonic()
        if kini < _rehat_sampai:
            return False
        if _gangguan:
            _rehat_sampai = kini + BATAS_WAKTU
        return True


def _catat(berhasil):
    global _rehat_sampai, _gangguan
    with _kunci:
        _gangguan = not berhasil
        _rehat_sampai = 0.0 if berhasil else time.monotonic() + REHAT


def isi(tabel, r):
    """Isi foto. Melempar TidakTersedia bila tidak bisa diambil dari mana pun."""
    if _nilai(r, "nama_file"):
        try:
            with open(_jalur(tabel, r), "rb") as fh:
                return fh.read()
        except OSError:
            pass
    if not _di_drive(r):
        raise TidakTersedia("file fotonya tidak ada di server")
    if not _boleh_mencoba():
        raise TidakTersedia("Google Drive sedang tidak terjangkau", sementara=True)
    if not _jatah.acquire(blocking=False):
        raise TidakTersedia("Google Drive sedang sibuk", sementara=True)
    try:
        data = _drive().unduh(r["drive_file_id"])
        _catat(berhasil=True)
    except drive.Berhenti:
        _catat(berhasil=False)
        raise TidakTersedia("Google Drive sedang tidak terjangkau", sementara=True) from None
    except drive.Galat:
        _catat(berhasil=True)          # Google menjawab; fotonya saja yang tidak ada
        raise TidakTersedia("fotonya tidak ditemukan di Google Drive") from None
    finally:
        _jatah.release()
    if hashlib.md5(data).hexdigest() != _nilai(r, "drive_md5"):
        raise TidakTersedia("isi foto di Google Drive tidak sama dengan catatan unggahan")
    return data
