# -*- coding: utf-8 -*-
"""Daftar berkas, formulir berkas, dan pencetakan dokumen.

Halaman terbesar aplikasi ini: satu formulir delapan tab yang menulis ke
sebelas tabel sekaligus. Penulisannya ada di formulir.py, pemeriksaannya di
dokumen/konteks.py, perakitan dokumennya di dokumen/terbitkan.py. Yang di
sini hanya urutan langkahnya.
"""
import threading
import urllib.parse as up

from flask import Blueprint, abort, g, jsonify, redirect, request

from .. import (aiw, formulir, foto_hp, izin, kabar, koreksi, lapang, nib, pbt, redaksi, redaksi_ai,
               redaksi_ingat, redaksi_pakai, referensi,
               riwayat_teks, samaran, unggah, web)
from ..dokumen import foto, konteks, risalah_kolektif, sk_kolektif, terbitkan
from ..util import ke_int
from .unduhan import _lampiran

bp = Blueprint("berkas", __name__)


# ------------------------------------------------------------------ halaman
@bp.get("/")
@bp.get("/berkas")
def daftar():
    """Saringan dan halamannya dibawa lewat query string (?hak=WAKAF&hal=2),
    supaya alamatnya bisa disimpan, dibagikan, dan tombol Kembali tetap jalan."""
    baris, ringkas = formulir.daftar(g.k, g.pengguna)
    a = request.args
    saringan = {"q": a.get("q", "").strip(), "hak": a.get("hak", ""),
                "status": a.get("status", ""), "kegiatan": a.get("kegiatan", ""),
                "kec": a.get("kec", ""), "desa": a.get("desa", ""),
                "lapang": a.get("lapang", "")}
    tersaring = formulir.saring(baris, saringan["q"], saringan["hak"], saringan["status"],
                                saringan["kegiatan"], saringan["kec"], saringan["desa"],
                                saringan["lapang"])
    per = ke_int(a.get("per"))
    saringan["per"] = per if per in web.PER_HALAMAN else web.PER_BAWAAN
    saringan["hal"] = max(1, ke_int(a.get("hal")) or 1)
    return web.halaman_daftar(g.k, g.pengguna, baris, ringkas, kabar.pesan(),
                              tersaring, saringan)


@bp.get("/berkas/baru")
def formulir_kosong():
    return web.halaman_form(g.k, g.pengguna, None, referensi.semua(g.k),
                            pesan=kabar.pesan())


@bp.get("/berkas/<int:bid>")
def satu(bid):
    return _halaman_satu(bid)


def _halaman_satu(bid, terbit_hasil=None):
    """Formulir satu berkas. terbit_hasil diisi sesudah menekan Cetak, supaya
    hasil cetakannya tampil di tab Cetak tanpa perlu pengalihan kedua."""
    pemilik = izin.pastikan_lihat(g.k, bid)
    d = konteks.muat(g.k, bid)
    if not d:
        return redirect("/berkas", 303)
    d["_terbit"] = formulir.terbit(g.k, bid)
    d["_koreksi"] = koreksi.riwayat(g.k, bid)
    return web.halaman_form(g.k, g.pengguna, d, referensi.semua(g.k),
                            konteks.periksa(g.k, bid), terbit_hasil, kabar.pesan(),
                            boleh_ubah=izin.boleh_ubah(g.pengguna, pemilik))


@bp.get("/berkas/salin/daftar")
def daftar_salin():
    """Pilihan berkas sumber untuk tombol "Salin dari…" di tiap kartu formulir.
    Semua berkas boleh jadi contoh, juga milik petugas lain (lihat izin.py);
    nama pemiliknya dicantumkan. Isian kartunya dibaca app.js dari
    /berkas/salin/<id>."""
    baris, _ = formulir.daftar(g.k, g.pengguna, semua=True)
    return jsonify([{"id": b["id"],
                     "label": f"{b['id']:04d} · {b['kode_hak'] or '-'} · "
                              f"{b['penerima'] or '(tanpa nama)'}"
                              + (f" · {b['desa']}" if b["desa"] else "")
                              + (f" · oleh {b['pemilik']}" if b["pemilik"] and
                                 b["dibuat_oleh"] != g.pengguna["id"] else "")}
                    for b in baris])


@bp.get("/berkas/salin/<int:bid>")
def sumber_salin(bid):
    """Isian satu berkas untuk disalin app.js: formulir baca-saja, tanpa foto,
    riwayat cetak, dan koreksinya. Tidak memakai izin.pastikan_lihat karena
    berkas siapa pun boleh jadi contoh; halaman /berkas/<id> tetap terjaga."""
    d = konteks.muat(g.k, bid)
    if not d:
        abort(404)
    d["foto"], d["_terbit"], d["_koreksi"] = [], [], []
    return web.halaman_form(g.k, g.pengguna, d, referensi.semua(g.k), boleh_ubah=False)


@bp.post("/berkas/aiw/urai")
def urai_aiw():
    """Teks halaman AIW/APAIW (hasil OCR di peramban) -> isian tab Pihak.
    Tidak menulis apa pun ke basis data; penerapannya di app.js, penyimpanannya
    lewat tombol Simpan biasa."""
    teks = request.form.get("teks", "")
    if len(teks) > aiw.BATAS_TEKS:
        return jsonify({"galat": "Teksnya terlalu panjang untuk satu halaman akta."}), 413
    return jsonify(aiw.urai(teks))


@bp.post("/berkas/pbt/urai")
def urai_pbt():
    """Teks Peta Bidang Tanah -> isian tab Bidang tanah (pbt.py). Sama seperti
    urai_aiw: tidak menulis apa pun ke basis data."""
    teks = request.form.get("teks", "")
    if len(teks) > pbt.BATAS_TEKS:
        return jsonify({"galat": "Teksnya terlalu panjang untuk satu lembar PBT."}), 413
    return jsonify(pbt.urai(teks, referensi.daftar_desa_ocr(g.k)))


@bp.get("/berkas/nib/cek")
def cek_nib():
    """Berkas lain yang ber-NIB sama, untuk peringatan di formulir. Berkas petugas
    lain ikut disebut (nomornya saja), karena justru itu yang perlu ketahuan."""
    daftar = nib.kembar(g.k, request.args.get("nib", ""), ke_int(request.args.get("desa_id")),
                        ke_int(request.args.get("kecuali")))
    return jsonify({"kembar": [
        {"id": b["id"], "nomor_berkas": b["nomor_berkas"], "nib": b["nib"], "desa": b["desa"],
         "kecamatan": b["kecamatan"],
         "boleh_buka": izin.boleh_lihat(g.pengguna, b["dibuat_oleh"])} for b in daftar]})


@bp.post("/berkas/riwayat/urai")
def urai_riwayat():
    """Tulisan berisi riwayat (ditempel, atau hasil OCR) -> baris Riwayat
    perolehan di tab Riwayat / hak asal (riwayat_teks.py). Tidak menulis apa
    pun ke basis data."""
    teks = request.form.get("teks", "")
    if len(teks) > riwayat_teks.BATAS_TEKS:
        return jsonify({"galat": "Tulisannya terlalu panjang."}), 413
    return jsonify(riwayat_teks.urai(teks))


def _samarkan_kiriman(isian=None):
    """Isian formulir (atau `isian`, memakai data pihak yang sama) -> (teks rapi, bagian tersamar, peta kode, galat).

    Dipakai pratinjau maupun pengiriman, supaya yang dikirim ke AI mustahil
    berbeda dari yang dilihat petugas."""
    f = request.form
    if isian is None:
        isian = f.getlist("isian")
    nama, lain, buka, tutup = (f.getlist(x) for x in
                               ("kenal_nama", "kenal_lain", "buka", "tutup"))
    if sum(map(len, isian)) > redaksi.BATAS_TEKS:
        return None, None, None, "Tulisannya terlalu panjang."
    if sum(map(len, nama + lain + buka + tutup)) > redaksi.BATAS_TEKS:
        return None, None, None, "Data pihak di formulir terlalu panjang."
    rapi = [samaran.buang_tak_terlihat(redaksi.rapikan(t)) for t in isian]
    bagian, peta = samaran.samarkan(rapi, nama + referensi.nama_tempat_dan_pejabat(g.k),
                                    lain, buka, tutup)
    return rapi, bagian, peta, None


@bp.post("/berkas/redaksi/siapkan")
def siapkan_redaksi():
    """Isian tab Riwayat atau Dokumen -> teks yang spasinya sudah rapi
    (redaksi.py), urut seperti kirimannya. Tidak menulis apa pun ke basis data.

    Dengan samar=1 tiap isian juga dipecah menjadi teks biasa dan kode pengganti
    data pemohon (samaran.py), untuk dilihat petugas sebelum dikirim ke AI."""
    if request.form.get("samar") != "1":
        isian = request.form.getlist("isian")
        if sum(map(len, isian)) > redaksi.BATAS_TEKS:
            return jsonify({"galat": "Tulisannya terlalu panjang."}), 413
        return jsonify({"isian": [{"nomor": i, "rapi": redaksi.rapikan(t)}
                                  for i, t in enumerate(isian)]})
    rapi, bagian, _, galat = _samarkan_kiriman()
    if galat:
        return jsonify({"galat": galat}), 413
    return jsonify({"isian": [{"nomor": i, "rapi": t, "bagian": b}
                              for i, (t, b) in enumerate(zip(rapi, bagian))],
                    "tanda": samaran.tanda([samaran.gabung(b) for b in bagian])})


# Tiap permintaan AI menahan satu dari 8 utas server sampai dijawab.
_JATAH_AI = threading.BoundedSemaphore(2)


@bp.post("/berkas/redaksi/periksa")
def periksa_redaksi():
    """Kirim teks tersamar ke AI dan kembalikan usulannya dengan data asli.

    `tanda` dari pratinjau harus cocok; kalau tidak, isiannya sudah berubah
    sejak dilihat petugas dan tidak ada yang dikirim. Isian yang sudah pernah
    diperiksa memakai hasil lama (redaksi_ingat.py), tidak dikirim lagi."""
    if not redaksi.ai_siap():
        return jsonify({"galat": "Pemeriksaan dengan AI belum diaktifkan."}), 404
    rapi, bagian, peta, galat = _samarkan_kiriman()
    if galat:
        return jsonify({"galat": galat}), 413
    kiriman = [samaran.gabung(b) for b in bagian]
    if not any(t.strip() for t in kiriman):
        return jsonify({"galat": "Belum ada isian yang bisa diperiksa."}), 422
    if samaran.tanda(kiriman) != request.form.get("tanda"):
        return jsonify({"galat": "Isian berubah sejak pratinjau. Periksa lagi teksnya."}), 409
    kenal = redaksi_ingat.cari(g.k, kiriman)
    baru = ["" if i in kenal else t for i, t in enumerate(kiriman)]
    n = sum(1 for t in baru if t.strip())
    catatan = f"redaksi-ai pengguna={g.pengguna['id']} isian={n}"
    usulan, token = {}, {"masuk": 0, "keluar": 0}
    if n:
        if not _JATAH_AI.acquire(blocking=False):
            return jsonify({"galat": "AI sedang dipakai petugas lain. "
                                     "Coba lagi sebentar lagi."}), 503
        try:
            usulan, token = redaksi_ai.perbaiki(baru)
        except redaksi_ai.Galat as ex:
            print(f"{catatan} galat={ex.jenis}", flush=True)
            redaksi_pakai.catat(g.k, g.pengguna["id"], n, len(kenal), ex.token, ex.jenis)
            return jsonify({"galat": str(ex)}), 502
        finally:
            _JATAH_AI.release()
    print(f"{catatan} masuk={token['masuk']} keluar={token['keluar']} hemat={len(kenal)}",
          flush=True)
    redaksi_pakai.catat(g.k, g.pengguna["id"], n, len(kenal), token)

    hasil, ingat = [], []
    for i, asal in enumerate(kiriman):
        jawab = kenal.get(i, usulan.get(i, asal))
        status = redaksi.periksa_jawaban(asal, jawab) if jawab != asal else "baik"
        hasil.append({"nomor": i, "status": status,
                      "baru": rapi[i] if status == "tolak" else samaran.kembalikan(jawab, peta)})
        if baru[i].strip() and status != "tolak":
            ingat.append((asal, jawab))
    if ingat:
        # Hasil yang nanti diterapkan petugas juga dianggap sudah diperiksa. Disamarkan
        # ulang dulu, karena begitulah bentuknya saat diperiksa lagi.
        _, bagian, _, _ = _samarkan_kiriman([h["baru"] for h in hasil])
        jadi = [samaran.gabung(b) for b in bagian or []]
        redaksi_ingat.simpan(g.k, [(t, t) for t, b, h in zip(jadi, baru, hasil)
                                   if b.strip() and h["status"] != "tolak"] + ingat)
    return jsonify({"isian": hasil, "hemat": len(kenal)})


# -------------------------------------------------- Risalah & SK kolektif
def _kembali_daftar():
    """Alamat daftar berkas yang dikirim formulir, tanpa kabar lamanya.
    Selain alamat /berkas di aplikasi ini, kembali ke /berkas polos."""
    alamat = request.form.get("kembali") or ""
    bagian = up.urlsplit(alamat)
    if bagian.scheme or bagian.netloc or bagian.path not in ("/", "/berkas"):
        return "/berkas", []
    tanya = [(a, b) for a, b in up.parse_qsl(bagian.query)
             if a not in ("pesan", "galat", "baik")]
    return "/berkas", tanya


def _unduh_kolektif(dokumen):
    """Rakit `dokumen` (sk_kolektif / risalah_kolektif) dari berkas yang dicentang
    di daftar. Tidak menulis apa pun: dokumennya langsung dikirim."""
    ids = sorted({i for i in (ke_int(x) for x in request.form.getlist("id")) if i})
    for bid in ids:
        izin.pastikan_lihat(g.k, bid)
    galat = dokumen.periksa(g.k, ids)
    if galat:
        jalur, tanya = _kembali_daftar()
        return redirect(jalur + "?" + up.urlencode(tanya + [("galat", " ".join(galat))]), 303)
    isi, nama = dokumen.rakit(g.k, ids, request.form)
    # ZIP: naskahnya DOCX, lampirannya XLSX
    return _lampiran(isi.getvalue(), "application/zip", nama)


@bp.post("/berkas/sk-kolektif")
def sk_kolektif_unduh():
    return _unduh_kolektif(sk_kolektif)


@bp.post("/berkas/risalah-kolektif")
def risalah_kolektif_unduh():
    return _unduh_kolektif(risalah_kolektif)


# ---------------------------------------------------- siap turun lapang
def _sebut_nomor(ids, maks=12):
    """0003, 0004, … dan 5 lainnya: kabar di alamat ada batas panjangnya."""
    teks = ", ".join(f"{i:04d}" for i in ids[:maks])
    return teks + (f", dan {len(ids) - maks} lainnya" if len(ids) > maks else "")


@bp.post("/berkas/turun-lapang")
def turun_lapang():
    """Pasang (siap=1) atau lepas (siap=0) tanda siap turun lapang pada berkas yang
    dicentang di daftar. Yang sudah berfoto atau bukan haknya diubah dilewati dan
    disebut nomornya; yang tandanya memang sudah begitu tidak dihitung."""
    siap = request.form.get("siap") == "1"
    ids = sorted({i for i in (ke_int(x) for x in request.form.getlist("id")) if i})
    pemilik = {bid: izin.pastikan_lihat(g.k, bid) for bid in ids}
    kena, berfoto, terkunci = [], [], []
    for bid in ids:
        if not izin.boleh_ubah(g.pengguna, pemilik[bid]):
            terkunci.append(bid)
        elif siap and lapang.jumlah_foto(g.k, bid):
            berfoto.append(bid)
        elif lapang.bertanda(g.k, bid) != siap:
            (lapang.pasang if siap else lapang.lepas)(g.k, bid)
            kena.append(bid)
    g.k.commit()

    kabar_ = []
    if kena:
        kabar_.append(f"{len(kena)} berkas ditandai siap turun lapang." if siap else
                      f"Tanda siap turun lapang dilepas dari {len(kena)} berkas.")
    else:
        kabar_.append("Tidak ada berkas yang diubah." if ids else "Centang dulu berkasnya.")
    if berfoto:
        kabar_.append(f"Dilewati karena sudah punya foto: {_sebut_nomor(berfoto)}.")
    if terkunci:
        kabar_.append(f"Dilewati karena hanya admin yang boleh mengubah: {_sebut_nomor(terkunci)}.")
    jalur, tanya = _kembali_daftar()
    return redirect(jalur + "?" + up.urlencode(
        tanya + [("baik" if kena else "galat", " ".join(kabar_))]), 303)


# ------------------------------------------------------------------- simpan
@bp.post("/berkas/baru")
def buat():
    bid = formulir.simpan(g.k, request.form, None, g.pengguna["id"])
    # Dokumen yang diunggah di langkah "Unggah dokumen" sebelum berkasnya ada.
    unggah.tautkan(g.k, request.form.get("titipan"), bid, g.pengguna["id"])
    return redirect(_simpan_foto(bid, "dibuat"), 303)


@bp.post("/berkas/<int:bid>")
def simpan(bid):
    izin.pastikan_ubah(g.k, bid)
    formulir.simpan(g.k, request.form, bid, g.pengguna["id"])
    return redirect(_simpan_foto(bid, "tersimpan"), 303)


def _simpan_foto(bid, pesan):
    """Susun ulang/hapus foto yang ada, lalu simpan unggahan baru.
    Kembalikan alamat tujuan sesudah menyimpan."""
    f = request.form
    if f.get("foto_ada") == "1":
        foto.atur(g.k, bid,
                  [x for x in (ke_int(v) for v in f.getlist("foto_id")) if x],
                  [x.strip() for x in f.getlist("foto_ket")])
    gagal, n = [], 0
    for unggahan in request.files.getlist("foto_baru"):
        if not unggahan.filename:
            continue
        galat = foto.simpan(g.k, bid, unggahan.filename, unggahan.read())
        if galat:
            gagal.append(galat)
        else:
            n += 1
    # Dipilih lewat pop-up "Pilih foto dari HP" (foto_hp.pilih)
    for fid in dict.fromkeys(x for x in (ke_int(v) for v in f.getlist("foto_hp")) if x):
        dari_hp = foto_hp.muat(g.k, g.pengguna, fid)
        galat = (foto_hp.tambahkan(g.k, dari_hp, bid) if dari_hp
                 else "Foto dari HP tidak ditemukan, mungkin sudah dihapus.")
        if galat:
            gagal.append(galat)
        else:
            n += 1
    g.k.commit()
    if gagal:
        teks = f"{len(gagal)} foto tidak tersimpan. " + " ".join(gagal)
        return f"/berkas/{bid}?galat={up.quote(teks)}#p-foto"
    if n:
        return f"/berkas/{bid}?baik={up.quote(f'Tersimpan, dengan {n} foto baru.')}#p-foto"
    return f"/berkas/{bid}?pesan={pesan}"


@bp.post("/berkas/<int:bid>/hapus")
@izin.perlu_admin
def hapus(bid):
    """Hanya admin. Menghapus berkas ikut membuang foto lapangan dan seluruh
    barisnya di sebelas tabel — tidak ada tong sampah."""
    foto.hapus_semua(g.k, bid)
    unggah.hapus_semua(g.k, bid)
    koreksi.hapus_semua(g.k, bid)
    g.k.execute("DELETE FROM berkas WHERE id=?", (bid,))
    g.k.commit()
    return redirect("/berkas?pesan=dihapus", 303)


# -------------------------------------------------------------------- cetak
@bp.post("/berkas/<int:bid>/siap-koreksi")
def siap_koreksi(bid):
    """Bekukan BAP, Risalah, dan SK sebagai PDF untuk diperiksa Koorsub di HP."""
    izin.pastikan_ubah(g.k, bid)
    try:
        koreksi.buat_putaran(g.k, bid, g.pengguna["id"])
    except Exception as ex:                                           # noqa: BLE001
        g.k.rollback()
        return redirect(f"/berkas/{bid}?" + up.urlencode({"galat": f"Siap koreksi gagal: {ex}"})
                        + "#p-terbit", 303)
    return redirect(f"/berkas/{bid}?pesan=koreksi_dikirim#p-terbit", 303)


@bp.post("/berkas/<int:bid>/cetak")
def cetak(bid):
    """Dokumen hanya boleh terbit kalau pemeriksaannya bersih dari galat —
    nomor yang telanjur keluar tidak bisa ditarik kembali.

    Kecuali surat tugas: tanpa nomor, dan terbit sebelum pemeriksaan lapang,
    jadi syaratnya sendiri diperiksa terbitkan.rakit()."""
    izin.pastikan_ubah(g.k, bid)
    jenis = request.form.get("jenis") or "semua"
    if jenis != "surat_tugas" and any(t == "galat" for t, _ in konteks.periksa(g.k, bid)):
        return redirect(f"/berkas/{bid}?pesan=galat_cetak", 303)
    if jenis == "semua":
        hasil = terbitkan.terbitkan_semua(g.k, bid, g.pengguna["id"])
    else:
        try:
            hasil = [(jenis, terbitkan.terbitkan(g.k, bid, jenis, g.pengguna["id"]), None)]
        except Exception as ex:                                       # noqa: BLE001
            hasil = [(jenis, None, str(ex))]
    return _halaman_satu(bid, hasil)
