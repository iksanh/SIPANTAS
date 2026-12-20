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
    """Tiga tampilan di satu alamat: galeri per berkas, foto satu berkas
    (?berkas=), dan foto yang belum terhubung (?tampil=belum)."""
    bid = ke_int(request.args.get("berkas"))
    if bid:
        return _foto_satu_berkas(bid)
    a = request.args
    saringan = {"tampil": "belum" if a.get("tampil") == "belum" else "", "q": a.get("q", "").strip()[:200],
                "kec": a.get("kec", ""), "desa": a.get("desa", "")}
    hal = ke_int(a.get("hal")) or 1
    album = foto_hp.galeri(g.k, g.pengguna)
    if saringan["tampil"]:
        saringan["kec"] = saringan["desa"] = ""
        isi, hal, akhir, total = _daftar_belum(saringan, hal)
    else:
        isi, hal, akhir, total = _isi_galeri(album, saringan, hal)
    isi = (f'<div class="judul"><div><h1>Foto dari HP</h1></div></div>'
           f'{_pilihan_tampil(album, saringan)}{_form_saring(album, saringan)}'
           f'{isi}{_halaman(saringan, hal, akhir, total)}')
    return web.layout("Foto dari HP", isi, g.pengguna, "/foto-hp", kabar.pesan())


def _foto_satu_berkas(bid):
    izin.pastikan_lihat(g.k, bid)
    baris = foto_hp.milik_berkas(g.k, bid)
    a = next((x for x in foto_hp.galeri(g.k, g.pengguna) if x["berkas_id"] == bid), None)
    keterangan = f'<p class="petunjuk">{_keterangan(a)}</p>' if a else ""
    kartu = "".join(_kartu(f, di_berkasnya=True) for f in baris)
    isi = (f'<div class="judul"><div><h1>Foto dari HP — berkas {e(a["nomor"]) if a else f"{bid:04d}"}</h1>'
           f'{keterangan}</div><div><a class="btn" href="/foto-hp">&larr; Galeri</a> '
           f'<a class="btn" href="/berkas/{bid}#p-foto">Buka berkas</a></div></div>'
           f'<p class="petunjuk" style="margin-bottom:.8rem">Tekan <b>Pakai</b> untuk menjadikan foto '
           f'lampiran BAP. <b>Lepaskan</b> kalau fotonya salah berkas.</p>'
           + (f'<div class="galeri">{kartu}</div>' if kartu else _kosong("Belum ada foto dari HP di berkas ini")))
    return web.layout("Foto dari HP", isi, g.pengguna, "/foto-hp", kabar.pesan())


def _kosong(teks):
    return f'<div class="kartu"><div class="kosong"><b>{teks}</b></div></div>'


def _alamat(saringan, **ubah):
    p = {n: v for n, v in {**saringan, **ubah}.items() if v}
    return e("/foto-hp" + ("?" + up.urlencode(p) if p else ""))


def _pilihan_tampil(album, saringan):
    n = sum(x["jumlah"] for x in album if x["berkas_id"] is None)

    def pilihan(tampil, label):
        tanda = ' utama" aria-current="page' if saringan["tampil"] == tampil else ""
        return f'<a class="btn kecil{tanda}" href="{_alamat({"tampil": tampil})}">{label}</a> '
    return f'<p style="margin-bottom:.75rem">{pilihan("", "Galeri")}{pilihan("belum", f"Belum terhubung ({n})")}</p>'


def _form_saring(album, saringan):
    """Dropdown langsung mengirim formulirnya (app.js pasangSaringanServer)."""
    if saringan["tampil"]:
        cari = "Nomor yang diketik di HP, catatan, pemotret…"
        pilih = '<input type="hidden" name="tampil" value="belum">'
    else:
        def hitung(kunci, baris):
            n = {}
            for x in baris:
                if x[kunci]:
                    n[x[kunci]] = n.get(x[kunci], 0) + 1
            # Pilihan dari alamat yang disimpan tetap tampil walau fotonya sudah tidak ada
            terpilih = saringan["kec" if kunci == "kecamatan" else "desa"]
            if terpilih:
                n.setdefault(terpilih, 0)
            return [(v, f"{v} ({n[v]})") for v in sorted(n)]
        cari = "Nomor berkas, NIB, pemohon, desa, atau kecamatan…"
        di_kec = [x for x in album if not saringan["kec"] or x["kecamatan"] == saringan["kec"]]
        pilih = ('<div class="saringan-pilih">'
                 + web.kotak("Kecamatan", "kec", hitung("kecamatan", album), saringan["kec"], "Semua kecamatan")
                 + web.kotak("Desa / Kelurahan", "desa", hitung("desa", di_kec), saringan["desa"],
                             "Semua desa/kelurahan")
                 + '</div><noscript><button class="btn" type="submit">Terapkan saringan</button></noscript>')
    bersih = ""
    if saringan["q"] or saringan["kec"] or saringan["desa"]:
        bersih = f'<a class="btn" href="{_alamat({"tampil": saringan["tampil"]})}">Hapus saringan</a>'
    return (f'<form class="saringan" method="get" action="/foto-hp" role="search" data-saring-otomatis>'
            f'<div><label for="cari-foto">Cari foto</label><div class="cari-kotak">'
            f'<input type="search" id="cari-foto" name="q" value="{e(saringan["q"])}" placeholder="{cari}" '
            f'autocomplete="off"><button class="btn utama" type="submit">Cari</button>{bersih}</div></div>'
            f'{pilih}</form>')


def _keterangan(a):
    letak = ", ".join(x for x in (a["desa"], a["kecamatan"]) if x)
    return " · ".join(e(x) for x in (a["pemohon"], letak, f'NIB {a["nib"]}' if a["nib"] else "") if x)


def _isi_galeri(album, saringan, hal):
    baris, hal, akhir, total = foto_hp.saring_galeri(
        album, saringan["q"], saringan["kec"], saringan["desa"], hal)
    if not baris:
        return _kosong("Tidak ada foto yang cocok dengan pencarian" if album
                       else "Belum ada foto yang dikirim dari HP"), hal, akhir, total
    return f'<div class="galeri">{"".join(_album(a) for a in baris)}</div>', hal, akhir, total


def _album(a):
    f = a["sampul"]
    if a["berkas_id"] is None:
        tujuan, isi = {"tampil": "belum", "q": a["nomor"]}, '<span class="cap kuning">belum terhubung</span>'
    else:
        letak = ", ".join(x for x in (a["desa"], a["kecamatan"]) if x)
        tujuan = {"berkas": a["berkas_id"]}
        isi = "".join(f"<span>{e(x)}</span>" for x in (a["pemohon"], letak) if x)
    tanggal = util.tanggal_pendek(f["diambil"][:10]) or f["diambil"][:10]
    return (f'<a class="album" href="{_alamat(tujuan)}">'
            f'<img src="{_alamat_gambar(f)}&amp;kecil=1" alt="" loading="lazy">'
            f'<span class="album-isi"><b>{e(a["nomor"])}</b>{isi}'
            f'<span class="petunjuk">{a["jumlah"]} foto · {e(tanggal)}</span></span></a>')


def _daftar_belum(saringan, hal):
    baris, hal, akhir, total = foto_hp.belum_terhubung(g.k, g.pengguna, saringan["q"], hal)
    if not baris:
        return _kosong("Tidak ada foto yang cocok dengan pencarian" if saringan["q"]
                       else "Tidak ada foto yang perlu dihubungkan"), hal, akhir, total
    pilihan = "".join(
        f'<option value="{r["id"]:04d} · {e(r["nomor_berkas"] or "tanpa nomor")}"></option>'
        for r in foto_hp.berkas_yang_boleh_diubah(g.k, g.pengguna))
    return (f'<div class="kartu"><div class="badan"><p class="petunjuk" style="margin-bottom:1rem">Nomor yang '
            f'diketik di HP tidak cocok dengan tepat satu berkas Anda. Hubungkan sendiri ke berkasnya.</p>'
            f'{"".join(_kartu(f) for f in baris)}</div></div>'
            f'<datalist id="pilihan-berkas">{pilihan}</datalist>'), hal, akhir, total


def _halaman(saringan, hal, akhir, total):
    if akhir == 1:
        return ""
    sebelum = (f'<a class="btn kecil" href="{_alamat(saringan, hal=hal - 1)}">&larr; Sebelumnya</a>'
               if hal > 1 else "")
    sesudah = (f'<a class="btn kecil" href="{_alamat(saringan, hal=hal + 1)}">Berikutnya &rarr;</a>'
               if hal < akhir else "")
    return f'<p style="margin:1rem 0">{sebelum} Halaman {hal} dari {akhir} ({total}) {sesudah}</p>'


def _alamat_gambar(f):
    return f'/foto-hp/{f["id"]}/gambar?v={foto.versi(f["nama_file"])}'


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


def _kartu(f, di_berkasnya=False):
    """di_berkasnya: nomor dan tautan berkas sudah ada di judul halaman, jadi
    nomornya hanya disebut kalau yang diketik di HP berbeda."""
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
    nomor, status = f'<b>{e(f["nomor_berkas"])}</b>', f"<div>{_status(f)}</div>"
    if di_berkasnya:
        sama = (f["nomor_berkas"] or "").strip() == (f["berkas_nomor"] or "").strip()
        nomor = "" if sama else f'<div class="petunjuk">Diketik di HP: {e(f["nomor_berkas"])}</div>'
        status = ""
    gambar = _alamat_gambar(f)
    return (f'<div class="foto-baris" style="margin-bottom:1rem">'
            f'<a href="{gambar}" target="_blank" rel="noopener">'
            f'<img src="{gambar}&amp;kecil=1" alt="Foto dari HP" loading="lazy"></a>'
            f'<div>{nomor}{catatan}'
            f'<div class="petunjuk">{e(f["pemotret"])} · {e(tanggal)} WITA · {lokasi}</div>'
            f'{status}'
            f'<div style="margin-top:.4rem">{tombol}</div></div></div>')


@bp.get("/foto-hp/<int:fid>/gambar")
def gambar(fid):
    f = _foto(fid)
    letak = foto_hp.gambar_kecil if request.args.get("kecil") else foto_hp.jalur
    try:
        j = send_file(letak(f["nama_file"]), mimetype="image/jpeg", max_age=86400)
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
