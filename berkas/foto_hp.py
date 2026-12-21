# -*- coding: utf-8 -*-
"""Foto kiriman aplikasi HP: kotak masuk yang terpisah dari lampiran BAP.

Isi tab "Foto lapangan" (dokumen/foto.py) langsung ikut tercetak di BAP. Foto
dari HP tidak boleh sampai ke sana hanya karena nomor berkasnya kebetulan
cocok, jadi singgah dulu di sini: tabel `foto_hp`, berkasnya di data/foto/hp/
(ikut cadangan harian data/foto/). Tombol Pakai menyalinnya ke lampiran.
"""
import datetime as dt
import io
import os
import re
import secrets

from . import db, izin, jalur as letak
from .dokumen import foto

DIR = os.path.join(letak.FOTO, "hp")
MAKS_KIRIMAN = 15 * 1024 * 1024
MAKS_PIKSEL = 60_000_000
PER_HALAMAN = 50
PER_GALERI = 24
PER_PILIH = 12                  # album per halaman di pop-up pilih foto
SISI_KECIL = 480                # piksel sisi terpanjang gambar di galeri
MAKS_HASIL_CARI = 20
# Waktu memotret dicatat menurut jam kantor, apa pun zona waktu servernya.
WITA = dt.timezone(dt.timedelta(hours=8))

KOLOM = ("SELECT f.*, p.nama AS pemotret, b.nomor_berkas AS berkas_nomor, "
         "b.dibuat_oleh AS berkas_pemilik FROM foto_hp f "
         "JOIN pengguna p ON p.id=f.pengguna_id LEFT JOIN berkas b ON b.id=f.berkas_id ")


def jalur(nama_file):
    return os.path.join(DIR, os.path.basename(nama_file or ""))


def _jalur_kecil(nama_file):
    return os.path.join(DIR, "kecil", os.path.basename(nama_file or ""))


def gambar_kecil(f):
    """Isi gambar kecil untuk galeri, dibuat saat pertama kali dibuka dari foto
    aslinya, di disk atau di Drive. Foto aslinya yang dipakai kalau pengecilannya
    gagal. Melempar drive_foto.TidakTersedia bila aslinya tidak bisa diambil."""
    from . import drive_foto                       # drive_foto juga memakai modul ini
    kecil = _jalur_kecil(f["nama_file"])
    try:
        with open(kecil, "rb") as fh:
            return fh.read()
    except OSError:
        pass
    asli = drive_foto.isi("foto_hp", f)
    if foto.Image is None:
        return asli
    # Ditulis ke nama sementara dulu: dua permintaan bisa datang berbarengan
    sementara = f"{kecil}.{secrets.token_hex(4)}"
    try:
        os.makedirs(os.path.dirname(kecil), exist_ok=True)
        with foto.Image.open(io.BytesIO(asli)) as g:
            g = foto.ImageOps.exif_transpose(g).convert("RGB")
            g.thumbnail((SISI_KECIL, SISI_KECIL))
            g.save(sementara, "JPEG", quality=80)
        os.replace(sementara, kecil)
        with open(kecil, "rb") as fh:
            return fh.read()
    except Exception:                                              # noqa: BLE001
        _hapus_file(sementara)
        return asli


def jpeg_utuh(isi):
    """Benar-benar JPEG yang bisa dibuka sampai akhir, bukan kiriman terpotong."""
    if isi[:3] != b"\xff\xd8\xff":
        return False
    if foto.Image is None:
        return isi.rstrip(b"\0")[-2:] == b"\xff\xd9"
    try:
        with foto.Image.open(io.BytesIO(isi)) as g:
            if g.format not in ("JPEG", "MPO") or g.width * g.height > MAKS_PIKSEL:
                return False
            g.load()
        return True
    except Exception:                                              # noqa: BLE001
        return False


def waktu(epoch_ms):
    """Epoch milidetik -> 'YYYY-MM-DD HH:MM:SS' WITA. ValueError kalau tak masuk akal."""
    try:
        t = dt.datetime.fromtimestamp(int(epoch_ms) / 1000, WITA)
    except (OverflowError, OSError, TypeError) as ex:
        raise ValueError("waktu") from ex
    if not 2000 <= t.year <= 2100:
        raise ValueError("waktu")
    return t.strftime("%Y-%m-%d %H:%M:%S")


# ------------------------------------------------------------ mencari berkas
def _sama(nomor):
    return re.sub(r"\s+", "", nomor or "").casefold()


def sebutan(berkas_id, nomor):
    """Nomor berkas seperti yang tampil di HP; #0012 bila belum bernomor."""
    return (nomor or "").strip() or f"#{berkas_id:04d}"


def berkas_yang_boleh_diubah(k, pengguna):
    """Berkas tujuan yang sah bagi pengguna ini — aturannya izin.boleh_ubah."""
    return [r for r in k.execute("SELECT id, nomor_berkas, dibuat_oleh FROM berkas ORDER BY id DESC")
            if izin.boleh_ubah(pengguna, r["dibuat_oleh"])]


def _berkas_tim(k):
    """Berkas yang boleh difoto petugas mana pun: bertanda Tinjau lapang, atau
    pernah dicetak Surat Tugasnya. Yang kedua menampung foto yang baru terkirim
    setelah BAP dicetak (tanda sudah lepas, HP pemotret tadinya tanpa sinyal)."""
    return [r for r in k.execute(
        "SELECT id, nomor_berkas FROM berkas b WHERE tinjau_lapang=1 OR EXISTS ("
        "SELECT 1 FROM dokumen_terbit d WHERE d.berkas_id=b.id AND d.jenis_dokumen='surat_tugas') "
        "ORDER BY id DESC")]


def berkas_tujuan_foto(k, pengguna):
    """Berkas yang boleh menerima foto dari pengguna ini: miliknya (izin.boleh_ubah)
    lebih dulu, lalu berkas tim (_berkas_tim)."""
    sendiri = berkas_yang_boleh_diubah(k, pengguna)
    ada = {r["id"] for r in sendiri}
    return list(sendiri) + [r for r in _berkas_tim(k) if r["id"] not in ada]


def daftar_tinjau(k):
    """Berkas bertanda Tinjau lapang untuk HP: data cap foto dan foto yang sudah masuk,
    per pemotret, supaya anggota tim tahu berkas itu sudah difoto."""
    hasil = []
    for r in k.execute("SELECT b.id, b.nomor_berkas, t.nib, d.nama AS desa, d.jenis AS desa_jenis, "
                       "c.nama AS kecamatan FROM berkas b "
                       "LEFT JOIN bidang_tanah t ON t.berkas_id=b.id "
                       "LEFT JOIN ref_desa d ON d.id=t.desa_id "
                       "LEFT JOIN ref_kecamatan c ON c.id=d.kecamatan_id "
                       "WHERE b.tinjau_lapang=1 ORDER BY b.id").fetchall():
        p = k.execute("SELECT nama FROM pihak WHERE berkas_id=? AND peran IN "
                      "('penerima_hak','pemohon') ORDER BY urut, id LIMIT 1", (r["id"],)).fetchone()
        pemotret = [{"nama": x["nama"] or "?", "jumlah": x["jumlah"], "terakhir": x["terakhir"]}
                    for x in k.execute(
                        "SELECT pg.nama, COUNT(*) AS jumlah, MAX(f.diterima) AS terakhir FROM foto_hp f "
                        "LEFT JOIN pengguna pg ON pg.id=f.pengguna_id WHERE f.berkas_id=? "
                        "GROUP BY f.pengguna_id, pg.nama ORDER BY COUNT(*) DESC, pg.nama", (r["id"],))]
        hasil.append({"id": r["id"], "nomor_berkas": sebutan(r["id"], r["nomor_berkas"]),
                      "nib": r["nib"], "desa": r["desa"], "desa_jenis": r["desa_jenis"],
                      "kecamatan": r["kecamatan"], "pemohon": p["nama"] if p else None,
                      "foto_masuk": sum(x["jumlah"] for x in pemotret), "pemotret": pemotret,
                      # Supaya HP tahu persis fotonya yang sudah sampai, tanpa menghitung dua kali
                      "kunci": [x["kunci"] for x in k.execute(
                          "SELECT kunci FROM foto_hp WHERE berkas_id=? ORDER BY id", (r["id"],))]})
    return hasil


def cocokkan(k, pengguna, nomor):
    """Id berkas yang nomornya sama: berkas milik pengguna ini bila ada, selain itu
    berkas tim, supaya nomor kembar tidak memutus penautan yang dulu berhasil."""
    cari = _sama(nomor)
    if not cari:
        return []
    sendiri = [r["id"] for r in berkas_yang_boleh_diubah(k, pengguna) if _sama(r["nomor_berkas"]) == cari]
    return sendiri or [r["id"] for r in _berkas_tim(k) if _sama(r["nomor_berkas"]) == cari]


def _nib_sama(cari, nib):
    """NIB sering hanya tersimpan nomor urutnya (lima angka terakhir). Kalau
    salah satunya begitu, yang dibandingkan nomor urutnya saja."""
    a, b = re.sub(r"\D", "", cari), re.sub(r"\D", "", nib or "")
    if not a or not b:
        return False
    if min(len(a), len(b)) <= 5:
        return a[-5:].zfill(5) == b[-5:].zfill(5)
    return a == b


def cari(k, pengguna, kata):
    """Berkas yang boleh dilihat pengguna ini, dicari lewat nomor berkas atau NIB.
    Untuk mengisi data foto di HP, jadi yang dikembalikan hanya seperlunya."""
    nomor = _sama(kata)
    if not nomor:
        return []
    mirip_nib = re.fullmatch(r"[\d.\-]+", nomor) is not None
    cocok = []
    for r in k.execute("SELECT b.id, b.nomor_berkas, b.dibuat_oleh, t.nib, d.nama AS desa, "
                       "d.jenis AS desa_jenis, c.nama AS kecamatan FROM berkas b "
                       "LEFT JOIN bidang_tanah t ON t.berkas_id=b.id "
                       "LEFT JOIN ref_desa d ON d.id=t.desa_id "
                       "LEFT JOIN ref_kecamatan c ON c.id=d.kecamatan_id ORDER BY b.id DESC"):
        milik_berkas_ini = _sama(r["nomor_berkas"])
        if not (nomor in (milik_berkas_ini, milik_berkas_ini.split("/")[0])
                or (mirip_nib and _nib_sama(nomor, r["nib"]))):
            continue
        if izin.boleh_lihat(pengguna, r["dibuat_oleh"]):
            cocok.append(r)
        if len(cocok) == MAKS_HASIL_CARI:
            break
    hasil = []
    for r in cocok:
        p = k.execute("SELECT nama FROM pihak WHERE berkas_id=? AND peran IN "
                      "('penerima_hak','pemohon') ORDER BY urut, id LIMIT 1", (r["id"],)).fetchone()
        hasil.append({"id": r["id"], "nomor_berkas": sebutan(r["id"], r["nomor_berkas"]),
                      "nib": r["nib"], "desa": r["desa"], "desa_jenis": r["desa_jenis"],
                      "kecamatan": r["kecamatan"], "pemohon": p["nama"] if p else None})
    return hasil


# ------------------------------------------------------------ menyimpan
def simpan(k, pengguna, data, isi):
    """Simpan satu kiriman. `kunci` yang sudah ada mengembalikan baris lamanya,
    karena HP mengirim ulang setiap kali jawabannya tidak sampai."""
    lama = k.execute("SELECT * FROM foto_hp WHERE kunci=?", (data["kunci"],)).fetchone()
    if lama:
        return dict(lama)
    # Berkas yang dipilih di HP didahulukan: nomornya bisa saja kembar. Nomornya
    # tetap harus sama, karena id berkas yang dihapus bisa dipakai berkas baru.
    cocok = [r["id"] for r in berkas_tujuan_foto(k, pengguna) if r["id"] == data["berkas_id"]
             and _sama(sebutan(r["id"], r["nomor_berkas"])) == _sama(data["nomor_berkas"])]
    cocok = cocok or cocokkan(k, pengguna, data["nomor_berkas"])
    os.makedirs(DIR, exist_ok=True)
    nama = f"{secrets.token_hex(16)}.jpg"
    try:
        with open(jalur(nama), "wb") as fh:
            fh.write(isi)
        k.execute(
            "INSERT INTO foto_hp (kunci,pengguna_id,berkas_id,nomor_berkas,catatan,diambil,"
            "lat,lon,akurasi,nama_file,diterima) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (data["kunci"], pengguna["id"], cocok[0] if len(cocok) == 1 else None,
             data["nomor_berkas"], data["catatan"], data["diambil"], data["lat"], data["lon"],
             data["akurasi"], nama, db.sekarang()))
        k.commit()
    except Exception:
        k.rollback()
        _buang(nama)
        # Dua kiriman yang sama tiba berbarengan: yang kalah memakai hasil yang menang.
        lama = k.execute("SELECT * FROM foto_hp WHERE kunci=?", (data["kunci"],)).fetchone()
        if lama:
            return dict(lama)
        raise
    return dict(k.execute("SELECT * FROM foto_hp WHERE kunci=?", (data["kunci"],)).fetchone())


def status(k, kunci):
    """Keadaan foto yang pernah dikirim HP. Yang tidak ada lagi berarti sudah
    dihapus lewat web. Kuncinya acak, jadi hanya HP pengirimnya yang tahu."""
    kunci = list(dict.fromkeys(kunci))
    if not kunci:
        return []
    tanda = ",".join("?" * len(kunci))
    ada = {r["kunci"]: r["berkas_id"] is not None for r in k.execute(
        f"SELECT kunci, berkas_id FROM foto_hp WHERE kunci IN ({tanda})", tuple(kunci))}
    return [{"kunci": n, "ada": n in ada, "terhubung": ada.get(n, False)} for n in kunci]


def _buang(nama):
    _hapus_file(jalur(nama))
    _hapus_file(_jalur_kecil(nama))


def _hapus_file(letak_file):
    try:
        os.remove(letak_file)
    except OSError:
        pass


# ------------------------------------------------------------ membaca
def muat(k, pengguna, fid):
    """Satu foto yang boleh dilihat pengguna ini, atau None."""
    r = k.execute(KOLOM + "WHERE f.id=?", (fid,)).fetchone()
    if r is None:
        return None
    boleh = milik(pengguna, r) or (
        r["berkas_id"] is not None and izin.boleh_lihat(pengguna, r["berkas_pemilik"]))
    return dict(r) if boleh else None


def milik(pengguna, f):
    return izin.admin(pengguna) or f["pengguna_id"] == pengguna["id"]


def boleh_ubah_berkas(pengguna, f):
    return f["berkas_id"] is not None and izin.boleh_ubah(pengguna, f["berkas_pemilik"])


def _iris(baris, hal, per):
    """(isi halaman, nomor halaman yang dipakai, halaman terakhir)."""
    akhir = max(1, -(-len(baris) // per))
    hal = max(1, min(hal, akhir))
    return baris[(hal - 1) * per:hal * per], hal, akhir


def _cocok_kata(cari, *isi):
    """Semua kata harus ada, jadi "ahmad tapa" menemukan Ahmad di Tapa."""
    teks = " ".join(str(x or "") for x in isi).lower()
    return all(x in teks for x in cari.lower().split())


def belum_terhubung(k, pengguna, cari="", hal=1):
    """(foto, halaman, halaman terakhir, jumlah) — yang terbaru dipotret di atas.
    Petugas melihat kirimannya sendiri, admin melihat semuanya."""
    baris = [dict(r) for r in k.execute(
        KOLOM + "WHERE f.berkas_id IS NULL ORDER BY f.diambil DESC, f.id DESC") if milik(pengguna, r)]
    baris = [f for f in baris if _cocok_kata(cari, f["nomor_berkas"], f["catatan"], f["pemotret"])]
    return _iris(baris, hal, PER_HALAMAN) + (len(baris),)


def galeri(k, pengguna):
    """Satu album per berkas yang boleh dilihat, yang fotonya terbaru di atas.
    Foto yang belum terhubung dikumpulkan per nomor yang diketik di HP."""
    album = {}
    for f in k.execute(
            "SELECT f.id, f.pengguna_id, f.berkas_id, f.nomor_berkas, f.diambil, f.nama_file, "
            "f.catatan, f.dipakai_foto_id, "
            "b.nomor_berkas AS berkas_nomor, b.dibuat_oleh AS berkas_pemilik, t.nib, "
            "d.nama AS desa, c.nama AS kecamatan FROM foto_hp f "
            "LEFT JOIN berkas b ON b.id=f.berkas_id LEFT JOIN bidang_tanah t ON t.berkas_id=b.id "
            "LEFT JOIN ref_desa d ON d.id=t.desa_id LEFT JOIN ref_kecamatan c ON c.id=d.kecamatan_id "
            "ORDER BY f.diambil DESC, f.id DESC"):
        if f["berkas_id"] is None:
            kunci, boleh = _sama(f["nomor_berkas"]), milik(pengguna, f)
        else:
            kunci, boleh = f["berkas_id"], izin.boleh_lihat(pengguna, f["berkas_pemilik"])
        if not boleh:
            continue
        if kunci not in album:
            nomor = f["nomor_berkas"] if f["berkas_id"] is None else (
                sebutan(f["berkas_id"], f["berkas_nomor"]))
            album[kunci] = {"berkas_id": f["berkas_id"], "nomor": nomor, "nib": f["nib"],
                            "desa": f["desa"], "kecamatan": f["kecamatan"], "pemohon": None,
                            "foto": []}
        album[kunci]["foto"].append(dict(f))
    for r in k.execute("SELECT berkas_id, nama FROM pihak WHERE peran IN ('penerima_hak','pemohon') "
                       "AND berkas_id IN (SELECT berkas_id FROM foto_hp) ORDER BY urut, id"):
        a = album.get(r["berkas_id"])
        if a and a["pemohon"] is None:
            a["pemohon"] = r["nama"]
    return list(album.values())


def saring_galeri(album, cari="", kecamatan="", desa="", hal=1, per=None):
    """(album, halaman, halaman terakhir, jumlah) yang cocok dengan saringannya."""
    baris = [a for a in album
             if (not kecamatan or a["kecamatan"] == kecamatan) and (not desa or a["desa"] == desa)
             and _cocok_kata(cari, a["nomor"], a["nib"], a["pemohon"], a["desa"], a["kecamatan"],
                             f"{a['berkas_id']:04d}" if a["berkas_id"] else "")]
    return _iris(baris, hal, per or PER_GALERI) + (len(baris),)


def milik_berkas(k, berkas_id):
    return [dict(r) for r in k.execute(
        KOLOM + "WHERE f.berkas_id=? ORDER BY f.diambil, f.id", (berkas_id,))]


def jumlah(k, berkas_id):
    return k.execute("SELECT COUNT(*) FROM foto_hp WHERE berkas_id=?", (berkas_id,)).fetchone()[0]


# ------------------------------------------------------------ mengubah
def hubungkan(k, fid, berkas_id):
    k.execute("UPDATE foto_hp SET berkas_id=? WHERE id=?", (berkas_id, fid))
    k.commit()


def tambahkan(k, f, berkas_id):
    """Jadikan lampiran berkas_id, dipilih dari formulir berkasnya. Yang belum
    terhubung ikut dihubungkan; foto berkas lain hanya disalin, jadi berkas
    asalnya tidak berubah. Kembalikan pesan galat, atau None."""
    if f["berkas_id"] is None:
        hubungkan(k, f["id"], berkas_id)
        f = {**f, "berkas_id": berkas_id}
    if f["berkas_id"] == berkas_id and f["dipakai_foto_id"] is not None:
        return "Foto itu sudah dipakai di berkas ini."
    return pakai(k, f, berkas_id)


def pakai(k, f, berkas_id=None):
    """Salin ke lampiran BAP. Kembalikan None bila berhasil, atau pesan galat."""
    from . import drive_foto                       # drive_foto juga memakai modul ini
    berkas_id = berkas_id or f["berkas_id"]
    try:
        isi = drive_foto.isi("foto_hp", f)
    except drive_foto.TidakTersedia as ex:
        if not drive_foto.ada("foto_hp", f):
            return "File fotonya tidak ditemukan di server."
        return f"Foto tidak bisa diambil: {ex}."
    galat = foto.simpan(k, berkas_id, f["nama_file"], isi, f["catatan"] or "")
    if galat:
        return galat
    if berkas_id == f["berkas_id"]:
        baru = k.execute("SELECT MAX(id) FROM foto_lapang WHERE berkas_id=?", (berkas_id,)).fetchone()[0]
        k.execute("UPDATE foto_hp SET dipakai_foto_id=? WHERE id=?", (baru, f["id"]))
    k.commit()
    return None


def hapus(k, f):
    r = k.execute("SELECT drive_file_id FROM foto_hp WHERE id=?", (f["id"],)).fetchone()
    if r:
        db.antre_buang_drive(k, r["drive_file_id"])
    k.execute("DELETE FROM foto_hp WHERE id=?", (f["id"],))
    k.commit()
    _buang(f["nama_file"])
