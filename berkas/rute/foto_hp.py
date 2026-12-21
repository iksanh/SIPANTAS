# -*- coding: utf-8 -*-
"""Halaman "Foto dari HP": menghubungkan kiriman HP ke berkas, lalu memakainya
sebagai lampiran BAP.

Foto yang bukan hak pembacanya dijawab 404, bukan 403 — nomor urutnya mudah
ditebak, dan keberadaannya pun bukan urusan petugas lain.
"""
import math
import re
import urllib.parse as up

from flask import Blueprint, Response, abort, g, redirect, request

from .. import drive_foto, foto_hp, izin, kabar, util, web
from ..dokumen import foto
from ..util import ke_int
from ..web import e

bp = Blueprint("foto_hp", __name__)

# Pilihan dari daftar: "0012 · 123/2026". Angka polos tetap dianggap nomor berkas.
POLA_PILIHAN = re.compile(r"^\s*(\d+)\s*·")
MAKS_CENTANG = 100


def _foto(fid):
    f = foto_hp.muat(g.k, g.pengguna, fid)
    if f is None:
        abort(404)
    return f


def _kembali(berkas_id=None, **pesan):
    tanya = ([("berkas", berkas_id)] if berkas_id else []) + [(n, v) for n, v in pesan.items() if v]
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


@bp.get("/foto-hp/pilih")
def pilih():
    """Potongan HTML untuk pop-up "Pilih foto dari HP" di formulir berkas
    (app.js pasangPilihHp). Hanya membaca; fotonya baru dipasang saat berkasnya
    disimpan, lewat medan foto_hp."""
    a = request.args
    bid = ke_int(a.get("berkas"))
    saringan = {"tampil": "", "q": a.get("q", "").strip()[:200], "kec": a.get("kec", ""), "desa": a.get("desa", "")}
    album = sorted(foto_hp.galeri(g.k, g.pengguna), key=lambda x: x["berkas_id"] != bid or bid is None)
    baris, hal, akhir, total = foto_hp.saring_galeri(
        album, saringan["q"], saringan["kec"], saringan["desa"], ke_int(a.get("hal")) or 1, foto_hp.PER_PILIH)
    isi = "".join(_album_pilih(x, bid) for x in baris) or _kosong(
        "Tidak ada foto yang cocok dengan pencarian" if album else "Belum ada foto yang dikirim dari HP")
    # Formulir berkas sudah punya id f_desa dan sejenisnya
    saring = _form_saring(album, saringan).replace('"f_', '"hp_f_')
    return saring + isi + _halaman(saringan, hal, akhir, total), 200, {
        "X-Potongan": "1", "Cache-Control": "no-store"}


def _album_pilih(a, bid):
    if a["berkas_id"] is None:
        tanda = '<span class="cap kuning">belum terhubung</span>'
    else:
        tanda = '<span class="cap hijau">berkas ini</span>' if a["berkas_id"] == bid else ""
    foto_foto = "".join(_foto_pilih(f, a, bid) for f in a["foto"])
    return (f'<section class="pilih-album"><h3>{e(a["nomor"])} {tanda}</h3>'
            f'<p class="petunjuk">{_keterangan(a)}</p><div class="pilih-kisi">{foto_foto}</div></section>')


def _foto_pilih(f, a, bid):
    gambar = _alamat_gambar(f)
    tanggal = f'{util.tanggal_pendek(f["diambil"][:10]) or f["diambil"][:10]} {f["diambil"][11:16]}'
    ket = " · ".join(x for x in (a["nomor"], f["catatan"], f"{tanggal} WITA") if x)
    terpakai = bid is not None and f["berkas_id"] == bid and f["dipakai_foto_id"] is not None
    return (f'<div class="pilih-foto"><label><input type="checkbox" data-foto-hp="{f["id"]}" '
            f'data-kecil="{gambar}&amp;kecil=1" data-ket="{e(ket)}"{" disabled" if terpakai else ""}>'
            f'<img src="{gambar}&amp;kecil=1" alt="{e(ket)}" loading="lazy"></label>'
            f'<div class="petunjuk">{"sudah dipakai" if terpakai else e(tanggal)} · '
            f'<a href="{gambar}" target="_blank" rel="noopener" data-lihat-foto data-ket="{e(ket)}">Lihat</a>'
            f'</div></div>')


def _foto_satu_berkas(bid):
    izin.pastikan_lihat(g.k, bid)
    baris = foto_hp.milik_berkas(g.k, bid)
    a = next((x for x in foto_hp.galeri(g.k, g.pengguna) if x["berkas_id"] == bid), None)
    keterangan = f'<p class="petunjuk">{_keterangan(a)}</p>' if a else ""
    kartu = "".join(_kartu(f, di_berkasnya=True) for f in baris)
    isi = (f'<div class="judul"><div><h1>Foto dari HP — berkas {e(a["nomor"]) if a else f"{bid:04d}"}</h1>'
           f'{keterangan}</div><div><a class="btn" href="/foto-hp">&larr; Galeri</a> '
           f'<a class="btn" href="/berkas/{bid}#p-foto">Buka berkas</a></div></div>'
           f'<p class="petunjuk" style="margin-bottom:.8rem"><b>Pakai</b> menjadikan foto '
           f'lampiran BAP. <b>Lepaskan</b> kalau fotonya salah berkas.</p>'
           + (_formulir(kartu, _tombol("pakai", "Pakai", "utama") + _tombol("lepas", "Lepaskan")
                        + _tombol(*TOMBOL_HAPUS), dari=bid) if kartu else _kosong("Belum ada foto dari HP di berkas ini")))
    return web.layout("Foto dari HP", isi, g.pengguna, "/foto-hp", kabar.pesan())


def _kosong(teks):
    return f'<div class="kartu"><div class="kosong"><b>{teks}</b></div></div>'


def _alamat(saringan, **ubah):
    p = {n: v for n, v in {**saringan, **ubah}.items() if v}
    return e("/foto-hp" + ("?" + up.urlencode(p) if p else ""))


def _pilihan_tampil(album, saringan):
    n = sum(len(x["foto"]) for x in album if x["berkas_id"] is None)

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
    f = a["foto"][0]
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
            f'<span class="petunjuk">{len(a["foto"])} foto · {e(tanggal)}</span></span></a>')


def _daftar_belum(saringan, hal):
    baris, hal, akhir, total = foto_hp.belum_terhubung(g.k, g.pengguna, saringan["q"], hal)
    if not baris:
        return _kosong("Tidak ada foto yang cocok dengan pencarian" if saringan["q"]
                       else "Tidak ada foto yang perlu dihubungkan"), hal, akhir, total
    pilihan = "".join(
        f'<option value="{r["id"]:04d} · {e(r["nomor_berkas"] or "tanpa nomor")}"></option>'
        for r in foto_hp.berkas_tujuan_foto(g.k, g.pengguna))
    tombol = ('<input name="berkas" list="pilihan-berkas" required autocomplete="off" '
              'aria-label="Hubungkan ke berkas" placeholder="Ketik nomor berkas">'
              + _tombol("hubungkan", "Hubungkan", "utama") + _tombol(*TOMBOL_HAPUS))
    return (f'<p class="petunjuk" style="margin-bottom:.8rem">Nomor yang diketik di HP tidak cocok dengan '
            f'tepat satu berkas Anda. Centang fotonya, lalu hubungkan ke berkasnya.</p>'
            f'{_formulir("".join(_kartu(f) for f in baris), tombol, q=saringan["q"])}'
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


def _bisa(f, aksi):
    """Boleh dan masuk akal? Dipakai rute untuk menolak, dan halaman untuk
    menentukan foto mana yang punya kotak centang."""
    if aksi == "hubungkan":
        return f["berkas_id"] is None and foto_hp.milik(g.pengguna, f)
    if f["dipakai_foto_id"] is not None:             # buang dulu dari tab Foto lapangan
        return False
    if aksi == "hapus":
        return foto_hp.milik(g.pengguna, f)
    return foto_hp.boleh_ubah_berkas(g.pengguna, f)  # pakai, lepas


def _formulir(kartu, tombol, **medan):
    """Kartu foto bercentang dengan satu bilah tombol untuk semua yang dicentang
    (app.js pasangPilihFoto)."""
    sembunyi = "".join(f'<input type="hidden" name="{n}" value="{e(v)}">' for n, v in medan.items() if v)
    bilah = (f'<div class="foto-bilah"><label data-pilih-semua hidden><input type="checkbox"> Pilih semua</label>'
             f'<span class="petunjuk" data-pilih-jumlah aria-live="polite">Centang fotonya dulu</span>'
             f'<span class="foto-bilah-tombol">{tombol}</span></div>') if 'name="foto"' in kartu else ""
    return (f'<form method="post" action="/foto-hp/aksi" data-pilih-foto>{sembunyi}{bilah}'
            f'<div class="galeri" data-kumpulan-foto>{kartu}</div></form>')


def _tombol(aksi, label, kelas="", tanya=""):
    tanya = f' formnovalidate onclick="return confirm(\'{tanya}\')"' if tanya else ""
    return f'<button class="btn kecil {kelas}" type="submit" name="aksi" value="{aksi}"{tanya}>{label}</button>'


TOMBOL_HAPUS = ("hapus", "Hapus", "bahaya", "Hapus semua foto yang dicentang dari server?")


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
    tanda = '<div><span class="cap hijau">dipakai di BAP</span></div>' if f["dipakai_foto_id"] is not None else ""
    centang = ""
    if any(_bisa(f, x) for x in ("hubungkan", "pakai", "hapus")):
        centang = (f'<label class="foto-centang"><input type="checkbox" name="foto" value="{f["id"]}" '
                   f'aria-label="Pilih foto ini"></label>')
    tanggal = f'{util.tanggal_pendek(f["diambil"][:10]) or f["diambil"][:10]} {f["diambil"][11:16]}'
    catatan = f"<div>{e(f['catatan'])}</div>" if f["catatan"] else ""
    nomor, status = f'<b>{e(f["nomor_berkas"])}</b>', f"<div>{_status(f)}</div>"
    if di_berkasnya:
        sama = (f["nomor_berkas"] or "").strip() == (f["berkas_nomor"] or "").strip()
        nomor = "" if sama else f'<div class="petunjuk">Diketik di HP: {e(f["nomor_berkas"])}</div>'
        status = ""
    gambar = _alamat_gambar(f)
    ket = " · ".join(x for x in (f["nomor_berkas"], f["catatan"], f["pemotret"], f"{tanggal} WITA") if x)
    return (f'<div class="foto-baris"><div class="foto-gambar">'
            f'<a href="{gambar}" target="_blank" rel="noopener" data-lihat-foto data-ket="{e(ket)}">'
            f'<img src="{gambar}&amp;kecil=1" alt="Foto dari HP" loading="lazy"></a>{centang}</div>'
            f'<div class="foto-isi">{nomor}{catatan}'
            f'<div class="petunjuk">{e(f["pemotret"])} · {e(tanggal)} WITA · {lokasi}</div>'
            f'{status}{tanda}</div></div>')


@bp.get("/foto-hp/<int:fid>/gambar")
def gambar(fid):
    f = _foto(fid)                                 # izin diperiksa sebelum Drive dihubungi
    try:
        isi = foto_hp.gambar_kecil(f) if request.args.get("kecil") else drive_foto.isi("foto_hp", f)
    except drive_foto.TidakTersedia as ex:
        if not ex.sementara:
            abort(404)
        return Response(drive_foto.PENGGANTI, 200, {"Content-Type": drive_foto.TIPE_PENGGANTI,
                                                    "Cache-Control": "no-store"})
    return Response(isi, 200, {"Content-Type": "image/jpeg",
                               "Cache-Control": "private, max-age=86400"})


def _cari_berkas(tulis):
    """(id berkas tujuan, None) atau (None, pesan galat)."""
    dipilih = POLA_PILIHAN.match(tulis)
    if dipilih:
        cocok = [r["id"] for r in foto_hp.berkas_tujuan_foto(g.k, g.pengguna)
                 if r["id"] == int(dipilih.group(1))]
    else:
        cocok = foto_hp.cocokkan(g.k, g.pengguna, tulis)
    if not cocok:
        return None, "Berkas itu tidak ditemukan, atau bukan berkas Anda."
    if len(cocok) > 1:
        return None, ("Ada beberapa berkas bernomor sama. Pilih salah satu dari daftar "
                      "yang muncul saat mengetik.")
    return cocok[0], None


HASIL = {"hubungkan": "terhubung. Centang lalu tekan Pakai untuk melampirkannya di BAP",
         "pakai": "ditambahkan ke lampiran BAP", "lepas": "dilepaskan dari berkas ini", "hapus": "dihapus"}


@bp.post("/foto-hp/aksi")
def aksi():
    """Satu aksi untuk semua foto yang dicentang. Foto yang bukan haknya, sudah
    dipakai di BAP, atau sudah tidak ada dilewati; sisanya tetap dikerjakan."""
    kerja = request.form.get("aksi")
    if kerja not in HASIL:
        abort(400)
    dari = ke_int(request.form.get("dari"))
    asal = {"berkas_id": dari} if dari else {"tampil": "belum", "q": request.form.get("q", "")}
    ids = list(dict.fromkeys(i for i in (ke_int(x) for x in request.form.getlist("foto")) if i))
    if not ids:
        return _kembali(**asal, galat="Centang dulu fotonya.")
    if len(ids) > MAKS_CENTANG:
        return _kembali(**asal, galat=f"Paling banyak {MAKS_CENTANG} foto sekali jalan.")
    if kerja == "hubungkan":
        tujuan, galat = _cari_berkas(request.form.get("berkas") or "")
        if galat:
            return _kembali(**asal, galat=galat)

    jadi = 0
    for fid in ids:
        f = foto_hp.muat(g.k, g.pengguna, fid)
        if f is None or not _bisa(f, kerja):
            continue
        if kerja == "hubungkan":
            foto_hp.hubungkan(g.k, fid, tujuan)
        elif kerja == "lepas":
            foto_hp.hubungkan(g.k, fid, None)
        elif kerja == "hapus":
            foto_hp.hapus(g.k, f)
        elif foto_hp.pakai(g.k, f):                  # pesan galat: filenya hilang atau rusak
            continue
        jadi += 1

    pesan = {}
    if jadi:
        pesan["baik"] = f"{jadi} foto {HASIL[kerja]}."
        # Berkas tim milik orang lain tidak bisa dibuka pengirimnya: tetap di daftar ini
        if kerja == "hubungkan" and izin.boleh_lihat(g.pengguna, izin.pemilik_berkas(g.k, tujuan)):
            asal = {"berkas_id": tujuan}
    if jadi < len(ids):
        pesan["galat"] = (f"{len(ids) - jadi} foto dilewati: sudah dipakai di BAP, filenya bermasalah, "
                          f"atau bukan foto Anda.")
    return _kembali(**asal, **pesan)
