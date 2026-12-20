# -*- coding: utf-8 -*-
"""Mencocokkan foto di disk server, basis data, dan Google Drive.

Hanya membaca: tidak mengunggah, memindah, membuang, atau mengubah basis data.
Bukti bahwa salinan di Drive utuh adalah MD5: Drive menghitung MD5 file yang
diterimanya, dan itu dibandingkan dengan MD5 file di disk yang dihitung ulang.
"""
import hashlib
import os
from dataclasses import dataclass, field

from . import foto_hp
from .dokumen import foto
from .drive_sinkron import BERES, kandidat, _jalur_lokal

FOLDER_FOTO = {"foto_lapang": lambda: foto.DIR_FOTO, "foto_hp": lambda: foto_hp.DIR}


@dataclass
class Hasil:
    total: int = 0
    cocok: int = 0
    masalah: list = field(default_factory=list)       # (label foto, [pesan])
    lebih_drive: list = field(default_factory=list)   # jalur di Drive
    lebih_disk: list = field(default_factory=list)    # jalur di disk


def _md5(jalur):
    h = hashlib.md5()
    with open(jalur, "rb") as fh:
        for potong in iter(lambda: fh.read(1 << 20), b""):
            h.update(potong)
    return h.hexdigest()


class _PetaDrive:
    def __init__(self, daftar, induk):
        self.file = {f["id"]: f for f in daftar}
        self.induk = induk

    def jalur(self, fid):
        """(jalur di bawah folder induk, dibuang?). Jalurnya None bila filenya
        tidak berada di bawah folder induk."""
        nama, dibuang = [], False
        while fid and fid != self.induk:
            f = self.file.get(fid)
            if f is None:
                return None, dibuang
            nama.append(f["nama"])
            dibuang = dibuang or f["trashed"]
            fid = f["induk"]
        if fid != self.induk:
            return None, dibuang
        akar = self.file.get(self.induk)
        return "/".join(reversed(nama)), dibuang or bool(akar and akar["trashed"])


def _periksa_foto(r, peta):
    pesan = []
    try:
        md5_lokal = _md5(_jalur_lokal(r))
    except OSError:
        md5_lokal = None
        pesan.append("file di server tidak ada")
    if r["drive_status"] != BERES:
        pesan.append(f"belum terunggah (status {r['drive_status'] or 'kosong'})")
        return pesan
    f = peta.file.get(r["drive_file_id"])
    if f is None:
        return pesan + ["tidak ada di Drive"]
    jalur, dibuang = peta.jalur(f["id"])
    if dibuang:
        pesan.append("ada di Sampah Drive")
    if md5_lokal:
        if f["md5"] != md5_lokal:
            pesan.append("isi di Drive beda dengan di server")
    elif f["md5"] != r["drive_md5"]:
        pesan.append("isi di Drive beda dengan catatan unggahan")
    if not dibuang and jalur != r["drive_letak"]:
        pesan.append(f"letak di Drive {jalur or '(di luar folder SIPANTAS)'}, "
                     f"tercatat {r['drive_letak']}")
    return pesan


def periksa(k, d, induk):
    semua = kandidat(k)
    buangan = {r["file_id"] for r in k.execute("SELECT file_id FROM drive_buang").fetchall()}
    k.commit()
    peta = _PetaDrive(d.daftar(), induk)
    h = Hasil(total=len(semua))

    for r in semua:
        pesan = _periksa_foto(r, peta)
        if pesan:
            h.masalah.append((f"{r['tabel']} {r['id']} ({r['nama_file']})", pesan))
        else:
            h.cocok += 1

    # Dari arah sebaliknya: yang ada di Drive atau di disk tetapi tidak tercatat.
    tercatat = {r["drive_file_id"] for r in semua if r["drive_file_id"]} | buangan
    for f in peta.file.values():
        if f["folder"] or f["id"] in tercatat:
            continue
        jalur, dibuang = peta.jalur(f["id"])
        if jalur is not None and not dibuang:
            h.lebih_drive.append(jalur)
    h.lebih_drive.sort()

    for tabel, folder in FOLDER_FOTO.items():
        nama = {r["nama_file"] for r in semua if r["tabel"] == tabel}
        try:
            isi = os.listdir(folder())
        except OSError:
            continue
        for n in sorted(isi):
            jalur = os.path.join(folder(), n)
            if n not in nama and os.path.isfile(jalur):
                h.lebih_disk.append(jalur)
    return h
