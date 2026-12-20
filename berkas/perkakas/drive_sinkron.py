# -*- coding: utf-8 -*-
"""Unggah foto ke Google Drive. File lokal tidak dihapus.

    python -m berkas.perkakas.drive_sinkron --dry-run        lihat rencananya saja
    python -m berkas.perkakas.drive_sinkron --batch-size 50  paling banyak 50 foto
    python -m berkas.perkakas.drive_sinkron                  semua yang tersisa

Boleh dihentikan kapan saja; perintah yang sama meneruskannya. Di server
dijalankan sipantas-drive.timer.
"""
import argparse
import contextlib
import os
import sys

from .. import db, drive, drive_sinkron


@contextlib.contextmanager
def kunci():
    """Satu proses saja. Kuncinya dilepas sistem operasi bila prosesnya mati,
    jadi tidak ada file kunci basi yang perlu dibersihkan."""
    fh = open(os.path.join(db.DIR_DATA, "drive.lock"), "a+")          # noqa: SIM115
    try:
        fh.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise drive.Berhenti("sinkron lain sedang berjalan") from None
        yield
    finally:
        fh.close()


def _jumlah(teks):
    n = int(teks)
    if n < 0:
        raise argparse.ArgumentTypeError("tidak boleh negatif")
    return n


def _gb(bita):
    return f"{bita / 1024 ** 3:.3f} GB"


def main(argv=None):
    p = argparse.ArgumentParser(prog="drive_sinkron", description="Unggah foto ke Google Drive.")
    p.add_argument("--dry-run", action="store_true", help="tampilkan rencana, tidak mengubah apa pun")
    p.add_argument("--batch-size", type=_jumlah, default=0, metavar="N",
                   help="paling banyak N foto sekali jalan (0 = semua)")
    a = p.parse_args(argv)
    k = db.sambung()
    try:
        if "drive_status" not in db.kolom_tabel(k, "foto_hp"):
            print("Basis data belum diperbarui. Nyalakan aplikasinya sekali dulu.")
            return 1
        if a.dry_run:
            h = drive_sinkron.rencana(k)
            print(f"Rencana: unggah {h.sisa} foto ({_gb(h.bita)}), pindah folder {h.pindah}, "
                  f"file lokal hilang {h.gagal}")
            return 0
        if not drive.aktif():
            print("Setelan DRIVE_* belum lengkap. Lihat DEPLOY.md bagian Google Drive.")
            return 1
        with kunci():
            h = drive_sinkron.jalankan(k, drive.sambung(), drive.folder_induk(), a.batch_size)
        print(f"Selesai: sukses {h.sukses}, gagal {h.gagal}, pindah folder {h.pindah}, "
              f"sisa {h.sisa}, total {_gb(h.bita)}")
        return 0
    except drive.Berhenti as ex:
        print(f"Berhenti: {ex}. Yang sudah terunggah tetap tercatat.")
        return 1
    finally:
        k.close()


if __name__ == "__main__":
    sys.exit(main())
