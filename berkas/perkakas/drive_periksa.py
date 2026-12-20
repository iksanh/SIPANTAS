# -*- coding: utf-8 -*-
"""Cocokkan foto di disk server dengan Google Drive. Hanya membaca.

    python -m berkas.perkakas.drive_periksa

Selesai dengan kode 0 bila semua cocok, 1 bila ada yang perlu dilihat.
Hasil bisa sesaat tidak cocok bila sipantas-drive.timer sedang berjalan;
ulangi sesudah timer selesai.
"""
import sys

from .. import db, drive, drive_periksa


def _cetak_daftar(judul, isi):
    print(f"{judul}: {len(isi)}")
    for baris in isi:
        print(f"  {baris}")


def main(argv=None):
    if argv:
        print("Perintah ini tidak memakai pilihan apa pun.")
        return 1
    if not drive.aktif():
        print("Setelan DRIVE_* belum lengkap. Lihat DEPLOY.md bagian Google Drive.")
        return 1
    k = db.sambung()
    try:
        if "drive_status" not in db.kolom_tabel(k, "foto_hp"):
            print("Basis data belum diperbarui. Nyalakan aplikasinya sekali dulu.")
            return 1
        h = drive_periksa.periksa(k, drive.sambung(), drive.folder_induk())
    except drive.Berhenti as ex:
        print(f"Berhenti: {ex}.")
        return 1
    finally:
        k.close()

    print(f"Foto di basis data: {h.total}")
    print(f"Cocok (ada di server dan Drive, isinya sama persis): {h.cocok}")
    print(f"Bermasalah: {len(h.masalah)}")
    for label, pesan in h.masalah:
        print(f"  {label}: {'; '.join(pesan)}")
    _cetak_daftar("File di Drive yang tidak tercatat", h.lebih_drive)
    _cetak_daftar("File di disk server yang tidak tercatat", h.lebih_disk)
    if h.masalah or h.lebih_drive or h.lebih_disk:
        print("ADA YANG PERLU DILIHAT")
        return 1
    print("SEMUA COCOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
