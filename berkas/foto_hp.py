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
MAKS_HASIL_CARI = 20
# Waktu memotret dicatat menurut jam kantor, apa pun zona waktu servernya.
WITA = dt.timezone(dt.timedelta(hours=8))

KOLOM = ("SELECT f.*, p.nama AS pemotret, b.nomor_berkas AS berkas_nomor, "
         "b.dibuat_oleh AS berkas_pemilik FROM foto_hp f "
         "JOIN pengguna p ON p.id=f.pengguna_id LEFT JOIN berkas b ON b.id=f.berkas_id ")


def jalur(nama_file):
    return os.path.join(DIR, os.path.basename(nama_file or ""))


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


def berkas_yang_boleh_diubah(k, pengguna):
    """Berkas tujuan yang sah bagi pengguna ini — aturannya izin.boleh_ubah."""
    return [r for r in k.execute("SELECT id, nomor_berkas, dibuat_oleh FROM berkas ORDER BY id DESC")
            if izin.boleh_ubah(pengguna, r["dibuat_oleh"])]


def cocokkan(k, pengguna, nomor):
    """Semua id berkas yang nomornya sama dan boleh diubah pengguna ini."""
    cari = _sama(nomor)
    return [r["id"] for r in berkas_yang_boleh_diubah(k, pengguna)
            if cari and _sama(r["nomor_berkas"]) == cari]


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
        hasil.append({"id": r["id"], "nomor_berkas": (r["nomor_berkas"] or "").strip() or f"#{r['id']:04d}",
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
    # Berkas yang dipilih di HP didahulukan: nomornya bisa saja kembar.
    cocok = [r["id"] for r in berkas_yang_boleh_diubah(k, pengguna) if r["id"] == data["berkas_id"]]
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
    try:
        os.remove(jalur(nama))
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


def daftar(k, pengguna, hal=1, hanya_belum=False):
    """(foto, halaman, jumlah seluruhnya) — yang terbaru dipotret di atas.
    Petugas melihat kirimannya sendiri, admin melihat semuanya."""
    syarat, nilai = "WHERE 1=1", ()
    if hanya_belum:
        syarat += " AND f.berkas_id IS NULL"
    if not izin.admin(pengguna):
        syarat, nilai = syarat + " AND f.pengguna_id=?", (pengguna["id"],)
    total = k.execute("SELECT COUNT(*) FROM foto_hp f " + syarat, nilai).fetchone()[0]
    hal = max(1, min(hal, halaman_akhir(total)))
    baris = k.execute(KOLOM + syarat + " ORDER BY f.diambil DESC, f.id DESC LIMIT ? OFFSET ?",
                      nilai + (PER_HALAMAN, (hal - 1) * PER_HALAMAN))
    return [dict(r) for r in baris], hal, total


def halaman_akhir(total):
    return max(1, -(-total // PER_HALAMAN))


def milik_berkas(k, berkas_id):
    return [dict(r) for r in k.execute(
        KOLOM + "WHERE f.berkas_id=? ORDER BY f.diambil, f.id", (berkas_id,))]


def jumlah(k, berkas_id):
    return k.execute("SELECT COUNT(*) FROM foto_hp WHERE berkas_id=?", (berkas_id,)).fetchone()[0]


# ------------------------------------------------------------ mengubah
def hubungkan(k, fid, berkas_id):
    k.execute("UPDATE foto_hp SET berkas_id=? WHERE id=?", (berkas_id, fid))
    k.commit()


def pakai(k, f):
    """Salin ke lampiran BAP. Kembalikan None bila berhasil, atau pesan galat."""
    try:
        with open(jalur(f["nama_file"]), "rb") as fh:
            isi = fh.read()
    except OSError:
        return "File fotonya tidak ditemukan di server."
    galat = foto.simpan(k, f["berkas_id"], f["nama_file"], isi, f["catatan"] or "")
    if galat:
        return galat
    baru = k.execute("SELECT MAX(id) FROM foto_lapang WHERE berkas_id=?",
                     (f["berkas_id"],)).fetchone()[0]
    k.execute("UPDATE foto_hp SET dipakai_foto_id=? WHERE id=?", (baru, f["id"]))
    k.commit()
    return None


def hapus(k, f):
    k.execute("DELETE FROM foto_hp WHERE id=?", (f["id"],))
    k.commit()
    _buang(f["nama_file"])
