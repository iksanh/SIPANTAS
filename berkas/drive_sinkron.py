# -*- coding: utf-8 -*-
"""Menyamakan foto di disk dengan Google Drive.

Foto selalu masuk ke disk dulu; modul ini yang menyusulkannya ke Drive. Aman
dihentikan kapan saja: ID file disimpan sebelum diunggah, jadi putaran
berikutnya meneruskan, bukan mengulang dari awal. File lokal tidak dihapus di sini.
"""
import hashlib
import os
import re
from dataclasses import dataclass

from . import db, foto_hp
from .dokumen import foto
from .drive import Galat, SudahAda, TidakAda

AKAR_FOTO = "Foto"
BERES, GAGAL = "migrated", "gagal"
TABEL = {"foto_lapang": foto.jalur, "foto_hp": foto_hp.jalur}
TIPE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


@dataclass
class Hasil:
    sukses: int = 0
    gagal: int = 0
    pindah: int = 0
    sisa: int = 0
    bita: int = 0


# ------------------------------------------------------------ letak di Drive
def _bersih(teks):
    """Jadikan satu nama folder: tanpa garis miring dan karakter terlarang."""
    teks = re.sub(r'[\x00-\x1f\\/:*?"<>|]+', "-", (teks or "").strip())
    return re.sub(r"\s+", " ", teks).strip(" .")[:100]


def _tahun(*tanggal):
    for t in tanggal:
        m = re.search(r"\b(?:19|20)\d{2}\b", t or "")
        if m:
            return m.group(0)
    return "Tanpa tahun"


def letak(r):
    """(folder, nama file) untuk satu baris kandidat(). Nama pemohon dan NIK
    sengaja tidak dipakai. ID foto membuat namanya tidak bertabrakan."""
    ext = os.path.splitext(r["nama_file"])[1].lower() or ".jpg"
    if r["berkas_id"] is None:
        nomor = _bersih(r["nomor_hp"]) or "Tanpa nomor"
        folder = f"{AKAR_FOTO}/Belum terhubung/{_tahun(r['diambil'])}/{nomor}"
        berkas = ""
    else:
        berkas = f"{r['berkas_id']:04d} "
        nib = _bersih(r["nib"]) or "Tanpa NIB"
        nomor = _bersih(r["nomor_berkas"]) or berkas.strip()
        folder = (f"{AKAR_FOTO}/{_bersih(r['jenis_hak'])}/"
                  f"{_tahun(r['tanggal_permohonan'], r['dibuat'])}/{nib} - {nomor}")
    if r["tabel"] == "foto_hp":
        t = r["diambil"]
        return folder, f"HP {berkas}{t[:10]} {t[11:13]}{t[14:16]} foto {r['id']}{ext}"
    return folder, f"BAP {berkas}foto {r['id']}{ext}"


def kandidat(k):
    """Semua foto beserta data yang menentukan letaknya."""
    hasil = []
    for tabel, khusus in (("foto_lapang", "NULL AS nomor_hp, NULL AS diambil"),
                          ("foto_hp", "f.nomor_berkas AS nomor_hp, f.diambil")):
        for r in k.execute(
                f"SELECT f.id, f.berkas_id, f.nama_file, f.drive_file_id, f.drive_status, f.drive_md5, "
                f"f.drive_letak, f.drive_waktu, {khusus}, b.nomor_berkas, b.tanggal_permohonan, "
                f"b.dibuat, h.nama AS jenis_hak, t.nib FROM {tabel} f "
                "LEFT JOIN berkas b ON b.id=f.berkas_id "
                "LEFT JOIN ref_jenis_hak h ON h.kode=b.jenis_hak_dimohon "
                "LEFT JOIN bidang_tanah t ON t.berkas_id=b.id ORDER BY f.id").fetchall():
            hasil.append({**dict(r), "tabel": tabel})
    return hasil


def _jalur_lokal(r):
    return TABEL[r["tabel"]](r["nama_file"])


def _antrean(semua):
    """Yang belum pernah gagal didahulukan, supaya foto yang rusak permanen
    tidak terus menyita jatah tiap putaran."""
    return sorted((r for r in semua if r["drive_status"] != BERES),
                  key=lambda r: (r["drive_status"] == GAGAL, r["drive_waktu"] or ""))


# ------------------------------------------------------------ folder
def _folder(k, d, induk, jalur):
    """ID folder di Drive, dibuat bertingkat bila belum ada."""
    sampai = ""
    for nama in jalur.split("/"):
        sampai = f"{sampai}/{nama}".lstrip("/")
        r = k.execute("SELECT folder_id, dibuat FROM drive_folder WHERE jalur=?",
                      (sampai,)).fetchone()
        k.commit()                      # jangan menahan transaksi selama ke Google
        fid, dibuat = (r["folder_id"], r["dibuat"]) if r else (d.id_baru(), 0)
        if not r:
            k.execute("INSERT INTO drive_folder (jalur,folder_id,dibuat) VALUES (?,?,0)",
                      (sampai, fid))
            k.commit()
        if not dibuat:
            try:
                d.buat_folder(fid, nama, induk)
            except SudahAda:
                pass                    # terputus tepat sesudah folder jadi
            k.execute("UPDATE drive_folder SET dibuat=1 WHERE jalur=?", (sampai,))
            k.commit()
        induk = fid
    return induk


def _lupakan_folder_hilang(k, d, jalur):
    """Ada folder yang dibuang lewat web Drive. Lupakan folder itu ke bawah
    supaya dibuat ulang, dan unggah lagi isinya yang masih ada di disk."""
    sampai = ""
    for nama in jalur.split("/"):
        sampai = f"{sampai}/{nama}".lstrip("/")
        r = k.execute("SELECT folder_id FROM drive_folder WHERE jalur=?", (sampai,)).fetchone()
        k.commit()
        if not r:
            return
        try:
            hilang = d.info(r["folder_id"])["trashed"]
        except TidakAda:
            hilang = True
        if hilang:
            break
    else:
        return
    bawah = sampai + "/"
    for f in k.execute("SELECT jalur FROM drive_folder").fetchall():
        if (f["jalur"] + "/").startswith(bawah):
            k.execute("DELETE FROM drive_folder WHERE jalur=?", (f["jalur"],))
    for r in kandidat(k):
        if (r["drive_letak"] or "").startswith(bawah):
            _unggah_ulang(k, r)
    k.commit()


def _unggah_ulang(k, r):
    """Kembalikan ke antrean, hanya bila file lokalnya masih ada."""
    if not os.path.isfile(_jalur_lokal(r)):
        return False
    k.execute(f"UPDATE {r['tabel']} SET drive_file_id=NULL, drive_status=NULL, drive_md5=NULL, "
              "drive_letak=NULL WHERE id=? AND nama_file=?", (r["id"], r["nama_file"]))
    return True


# ------------------------------------------------------------ satu foto
def _tulis(k, r, **nilai):
    """Nama file ikut dicocokkan karena SQLite memakai ulang id foto yang sudah
    dihapus. False berarti fotonya sudah tidak ada."""
    nilai["drive_waktu"] = db.sekarang()
    kolom = ", ".join(f"{n}=?" for n in nilai)
    c = k.execute(f"UPDATE {r['tabel']} SET {kolom} WHERE id=? AND nama_file=?",
                  (*nilai.values(), r["id"], r["nama_file"]))
    k.commit()
    return c.rowcount > 0


def _buang(d, fid):
    try:
        d.buang(fid)
    except TidakAda:
        pass


def _unggah(k, d, induk, r):
    """Unggah dan cocokkan satu foto. Kembalikan ukurannya, atau None bila
    fotonya dihapus petugas sementara itu. Kegagalan dilempar sebagai Galat."""
    folder, nama = letak(r)
    try:
        with open(_jalur_lokal(r), "rb") as fh:
            isi = fh.read()
    except OSError:
        raise Galat("file lokalnya tidak ada") from None
    md5 = hashlib.md5(isi).hexdigest()

    fid = r["drive_file_id"]
    if not fid:
        fid = d.id_baru()
        if not _tulis(k, r, drive_file_id=fid):
            return None
    try:
        tujuan = _folder(k, d, induk, folder)
        try:
            d.unggah(fid, nama, tujuan, isi,
                     TIPE.get(os.path.splitext(nama)[1], "application/octet-stream"))
        except SudahAda:
            d.pindah(fid, nama, tujuan)     # letaknya bisa berubah sejak terputus
        info = d.info(fid)
    except TidakAda:
        _lupakan_folder_hilang(k, d, folder)
        _tulis(k, r, drive_file_id=None)
        raise Galat("folder atau filenya hilang dari Drive") from None
    if info["trashed"] or info["md5"] != md5:
        _buang(d, fid)
        _tulis(k, r, drive_file_id=None)
        if info["trashed"]:
            _lupakan_folder_hilang(k, d, folder)
            raise Galat("foldernya ada di Sampah Drive")
        raise Galat("MD5 di Drive tidak sama")

    if not _tulis(k, r, drive_status=BERES, drive_md5=md5, drive_letak=f"{folder}/{nama}"):
        db.antre_buang_drive(k, fid)
        k.commit()
        return None
    return len(isi)


def _pindahkan(k, d, induk, r):
    folder, nama = letak(r)
    try:
        d.pindah(r["drive_file_id"], nama, _folder(k, d, induk, folder))
    except TidakAda:
        _lupakan_folder_hilang(k, d, folder)
        try:
            d.info(r["drive_file_id"])
        except TidakAda:
            if not _unggah_ulang(k, r):
                raise Galat("hilang dari Drive dan tidak ada lagi di disk") from None
            k.commit()
        raise Galat("folder atau filenya hilang dari Drive") from None
    if d.info(r["drive_file_id"])["trashed"]:
        # Yang dibuang bisa foldernya, bisa filenya sendiri.
        _lupakan_folder_hilang(k, d, folder)
        if _unggah_ulang(k, r):
            db.antre_buang_drive(k, r["drive_file_id"])
        k.commit()
        raise Galat("ada di Sampah Drive")
    k.execute(f"UPDATE {r['tabel']} SET drive_letak=? WHERE id=? AND nama_file=?",
              (f"{folder}/{nama}", r["id"], r["nama_file"]))
    k.commit()


def _kosongkan_buangan(k, d, lapor):
    antre = [r["file_id"] for r in k.execute("SELECT file_id FROM drive_buang").fetchall()]
    k.commit()
    for fid in antre:
        try:
            _buang(d, fid)
        except Galat as ex:
            lapor(f"gagal membuang satu file: {ex}")
            continue
        k.execute("DELETE FROM drive_buang WHERE file_id=?", (fid,))
        k.commit()


# ------------------------------------------------------------ pintu masuk
def jalankan(k, d, induk, batas=0, lapor=print):
    """Satu putaran. `batas` = foto yang diunggah paling banyak, 0 = semua.
    drive.Berhenti diteruskan ke pemanggil; yang sudah selesai tetap tercatat."""
    h = Hasil()
    _kosongkan_buangan(k, d, lapor)
    semua = kandidat(k)
    k.commit()
    antre = _antrean(semua)
    h.sisa = len(antre)
    for r in antre[:batas or None]:
        try:
            bita = _unggah(k, d, induk, r)
        except Galat as ex:
            _tulis(k, r, drive_status=GAGAL)
            h.gagal += 1
            lapor(f"gagal {r['tabel']} {r['id']}: {ex}")
            continue
        h.sisa -= 1
        if bita is not None:
            h.sukses += 1
            h.bita += bita
    for r in semua:
        if r["drive_status"] == BERES and r["drive_letak"] != "/".join(letak(r)):
            try:
                _pindahkan(k, d, induk, r)
                h.pindah += 1
            except Galat as ex:
                h.gagal += 1
                lapor(f"gagal memindahkan {r['tabel']} {r['id']}: {ex}")
    return h


def rencana(k, lapor=print):
    """Yang akan dikerjakan jalankan(), tanpa mengubah dan tanpa menghubungi Google."""
    h, folder = Hasil(), {}
    for r in kandidat(k):
        if r["drive_status"] == BERES:
            h.pindah += r["drive_letak"] != "/".join(letak(r))
            continue
        try:
            h.bita += os.path.getsize(_jalur_lokal(r))
        except OSError:
            h.gagal += 1
            lapor(f"file lokal tidak ada: {r['tabel']} {r['id']}")
            continue
        h.sisa += 1
        nama = letak(r)[0]
        folder[nama] = folder.get(nama, 0) + 1
    for nama in sorted(folder):
        lapor(f"{folder[nama]:4d} foto -> {nama}")
    return h
