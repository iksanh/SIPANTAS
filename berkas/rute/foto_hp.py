# -*- coding: utf-8 -*-
"""Halaman "Foto dari HP": menghubungkan kiriman HP ke berkas, lalu memakainya
sebagai lampiran BAP.

Foto yang bukan hak pembacanya dijawab 404, bukan 403 — nomor urutnya mudah
ditebak, dan keberadaannya pun bukan urusan petugas lain.
"""
import math
import re
import urllib.parse as up

from flask import Blueprint, abort, g, redirect, request, send_file

from .. import foto_hp, izin, kabar, util, web
from ..dokumen import foto
from ..util import ke_int
from ..web import e

bp = Blueprint("foto_hp", __name__)

# Pilihan dari daftar: "0012 · 123/2026". Angka polos tetap dianggap nomor berkas.
POLA_PILIHAN = re.compile(r"^\s*(\d+)\s*·")


def _foto(fid):
    f = foto_hp.muat(g.k, g.pengguna, fid)
    if f is None:
        abort(404)
    return f


def _kembali(berkas_id=None, **pesan):
    tanya = ([("berkas", berkas_id)] if berkas_id else []) + list(pesan.items())
    return redirect("/foto-hp" + ("?" + up.urlencode(tanya) if tanya else ""), 303)


@bp.get("/foto-hp")
def daftar():
    bid = ke_int(request.args.get("berkas"))
    if bid:
        izin.pastikan_lihat(g.k, bid)
        baris, saringan, halaman = foto_hp.milik_berkas(g.k, bid), "", ""
        judul = f"Foto dari HP — berkas {bid:04d}"
        kosong = "Belum ada foto dari HP di berkas ini"
        aksi = f'<a class="btn" href="/berkas/{bid}#p-foto">&larr; Berkas</a>'
        petunjuk = ("Tekan <b>Pakai</b> untuk menjadikan foto lampiran BAP. "
                    "<b>Lepaskan</b> kalau fotonya salah berkas.")
    else:
        hanya_belum = request.args.get("tampil") == "belum"
        baris, hal, total = foto_hp.daftar(
            g.k, g.pengguna, ke_int(request.args.get("hal")) or 1, hanya_belum)
        saringan, halaman = _saringan(hanya_belum), _halaman(hal, total, hanya_belum)
        judul, aksi = "Foto dari HP", ""
        kosong = ("Tidak ada foto yang perlu dihubungkan" if hanya_belum
                  else "Belum ada foto yang dikirim dari HP")
        petunjuk = ("Foto yang nomornya cocok dengan tepat satu berkas Anda langsung terhubung. "
                    "Yang <b>belum terhubung</b> perlu Anda hubungkan sendiri. Foto baru masuk BAP "
                    "setelah Anda menekan <b>Pakai</b>.")
    pilihan = "".join(
        f'<option value="{r["id"]:04d} · {e(r["nomor_berkas"] or "tanpa nomor")}"></option>'
        for r in foto_hp.berkas_yang_boleh_diubah(g.k, g.pengguna)) if not bid and any(f["berkas_id"] is None for f in baris) else ""
    kartu = "".join(_kartu(f) for f in baris) or f'<div class="kosong"><b>{kosong}</b></div>'
    isi = (f'<div class="judul"><div><h1>{judul}</h1></div>{aksi}</div>'
           f'<div class="kartu"><div class="badan"><p class="petunjuk" style="margin-top:0">{petunjuk}</p>'
           f'{saringan}{kartu}{halaman}</div></div>'
           f'<datalist id="pilihan-berkas">{pilihan}</datalist>')
    return web.layout(judul, isi, g.pengguna, "/foto-hp", kabar.pesan())


def _saringan(hanya_belum):
    def pilihan(alamat, label, aktif):
        tanda = ' utama" aria-current="page' if aktif else ""
        return f'<a class="btn kecil{tanda}" href="{alamat}">{label}</a> '
    return ('<p style="margin:.8rem 0 1rem">' + pilihan("/foto-hp", "Semua", not hanya_belum)
            + pilihan("/foto-hp?tampil=belum", "Belum terhubung", hanya_belum) + '</p>')


def _halaman(hal, total, hanya_belum):
    akhir = foto_hp.halaman_akhir(total)
    if akhir == 1:
        return ""
    alamat = "/foto-hp?" + ("tampil=belum&amp;" if hanya_belum else "") + "hal="
    sebelum = f'<a class="btn kecil" href="{alamat}{hal - 1}">&larr; Sebelumnya</a>' if hal > 1 else ""
    sesudah = f'<a class="btn kecil" href="{alamat}{hal + 1}">Berikutnya &rarr;</a>' if hal < akhir else ""
    return f'<p>{sebelum} Halaman {hal} dari {akhir} {sesudah}</p>'


def _tombol(f, aksi, label, kelas="", tanya=""):
    tanya = f' onsubmit="return confirm(\'{tanya}\')"' if tanya else ""
    return (f'<form method="post" action="/foto-hp/{f["id"]}/{aksi}" style="display:inline"{tanya}>'
            f'<button class="btn kecil {kelas}" type="submit">{label}</button></form> ')


def _status(f):
    """Terhubung ke berkas mana, dengan tautan kalau berkasnya boleh dibuka."""
    if f["berkas_id"] is None:
        return '<span class="cap kuning">belum terhubung</span>'
    nama = f'Berkas {e(f["berkas_nomor"] or "")}'.strip() + f' ({f["berkas_id"]:04d})'
    if izin.boleh_lihat(g.pengguna, f["berkas_pemilik"]):
        nama = f'<a href="/berkas/{f["berkas_id"]}#p-foto">{nama}</a>'
    return f'<span class="cap hijau">terhubung</span> {nama}'


def _kartu(f):
    if f["lat"] is None:
        lokasi = "Tanpa lokasi"
    else:
        titik = f"{f['lat']:.6f}, {f['lon']:.6f}"
        akurasi = f" (±{math.ceil(f['akurasi'])} m)" if f["akurasi"] is not None else ""
        lokasi = (f'<a href="https://www.google.com/maps?q={f["lat"]:.6f},{f["lon"]:.6f}" '
                  f'target="_blank" rel="noopener noreferrer">{titik}</a>{akurasi}')
    tombol = ""
    if f["berkas_id"] is None:
        tombol = (f'<form method="post" action="/foto-hp/{f["id"]}/hubungkan" class="simpan-baris">'
                  f'<input name="berkas" list="pilihan-berkas" required autocomplete="off" '
                  f'aria-label="Hubungkan ke berkas" placeholder="Ketik nomor berkas">'
                  f'<button class="btn kecil utama" type="submit">Hubungkan</button></form>')
    elif f["dipakai_foto_id"] is not None:
        tombol = '<span class="cap hijau">dipakai di BAP</span>'
    elif foto_hp.boleh_ubah_berkas(g.pengguna, f):
        tombol = _tombol(f, "pakai", "Pakai", "utama") + _tombol(f, "lepas", "Lepaskan")
    if f["dipakai_foto_id"] is None and foto_hp.milik(g.pengguna, f):
        tombol += _tombol(f, "hapus", "Hapus", tanya="Hapus foto ini dari server?")
    tanggal = f'{util.tanggal_pendek(f["diambil"][:10]) or f["diambil"][:10]} {f["diambil"][11:16]}'
    catatan = f"<div>{e(f['catatan'])}</div>" if f["catatan"] else ""
    gambar = f'/foto-hp/{f["id"]}/gambar?v={foto.versi(f["nama_file"])}'
    return (f'<div class="foto-baris" style="margin-bottom:1rem">'
            f'<a href="{gambar}" target="_blank" rel="noopener">'
            f'<img src="{gambar}" alt="Foto dari HP" loading="lazy"></a>'
            f'<div><b>{e(f["nomor_berkas"])}</b>{catatan}'
            f'<div class="petunjuk">{e(f["pemotret"])} · {e(tanggal)} WITA · {lokasi}</div>'
            f'<div>{_status(f)}</div>'
            f'<div style="margin-top:.4rem">{tombol}</div></div></div>')


@bp.get("/foto-hp/<int:fid>/gambar")
def gambar(fid):
    f = _foto(fid)
    try:
        j = send_file(foto_hp.jalur(f["nama_file"]), mimetype="image/jpeg", max_age=86400)
    except OSError:
        abort(404)
    j.headers["Cache-Control"] = "private, max-age=86400"
    return j


@bp.post("/foto-hp/<int:fid>/hubungkan")
def hubungkan(fid):
    f = _foto(fid)
    if not foto_hp.milik(g.pengguna, f):
        abort(404)
    if f["berkas_id"] is not None:
        return _kembali(galat="Foto itu sudah terhubung ke berkas.")
    tulis = request.form.get("berkas") or ""
    dipilih = POLA_PILIHAN.match(tulis)
    if dipilih:
        cocok = [r["id"] for r in foto_hp.berkas_yang_boleh_diubah(g.k, g.pengguna)
                 if r["id"] == int(dipilih.group(1))]
    else:
        cocok = foto_hp.cocokkan(g.k, g.pengguna, tulis)
    if not cocok:
        return _kembali(galat="Berkas itu tidak ditemukan, atau bukan berkas Anda.")
    if len(cocok) > 1:
        return _kembali(galat="Ada beberapa berkas bernomor sama. Pilih salah satu dari daftar "
                              "yang muncul saat mengetik.")
    foto_hp.hubungkan(g.k, fid, cocok[0])
    return _kembali(cocok[0], baik="Foto terhubung. Tekan Pakai untuk melampirkannya di BAP.")


def _untuk_berkas(fid):
    """Foto yang berkasnya boleh diubah pengguna ini dan belum dipakai."""
    f = _foto(fid)
    if f["berkas_id"] is None:
        return f, _kembali(galat="Hubungkan fotonya ke berkas dulu.")
    izin.pastikan_ubah(g.k, f["berkas_id"])
    if f["dipakai_foto_id"] is not None:
        return f, _kembali(f["berkas_id"], galat="Foto itu sudah dipakai di BAP. Buang dulu dari "
                                                 "tab Foto lapangan.")
    return f, None


@bp.post("/foto-hp/<int:fid>/pakai")
def pakai(fid):
    f, tolak = _untuk_berkas(fid)
    if tolak:
        return tolak
    galat = foto_hp.pakai(g.k, f)
    if galat:
        return _kembali(f["berkas_id"], galat=galat)
    return _kembali(f["berkas_id"], baik="Foto ditambahkan ke lampiran BAP.")


@bp.post("/foto-hp/<int:fid>/lepas")
def lepas(fid):
    f, tolak = _untuk_berkas(fid)
    if tolak:
        return tolak
    foto_hp.hubungkan(g.k, fid, None)
    return _kembali(f["berkas_id"], baik="Foto dilepaskan dari berkas ini.")


@bp.post("/foto-hp/<int:fid>/hapus")
def hapus(fid):
    f = _foto(fid)
    if not foto_hp.milik(g.pengguna, f):
        abort(404)
    if f["dipakai_foto_id"] is not None:
        return _kembali(f["berkas_id"], galat="Foto itu sudah dipakai di BAP. Buang dulu dari "
                                              "tab Foto lapangan.")
    foto_hp.hapus(g.k, f)
    return _kembali(f["berkas_id"], baik="Foto dihapus.")
