# -*- coding: utf-8 -*-
"""Login Google sekali di laptop, lalu tulis setelan DRIVE_* ke satu file.

    python -m berkas.perkakas.drive_masuk

Peramban terbuka untuk meminta izin. Hasilnya di ~/sipantas-rahasia/drive.env;
isinya rahasia, tidak dicetak dan tidak boleh masuk repo.
"""
import argparse
import os
import sys

from .. import drive, jalur, konfigurasi

FOLDER = os.path.join(os.path.expanduser("~"), "sipantas-rahasia")


def minta_izin(file_rahasia):
    """Peramban mengirim izinnya kembali ke porta sementara di komputer ini.
    prompt=consent: tanpa itu login kedua tidak memberi refresh token lagi."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    alur = InstalledAppFlow.from_client_secrets_file(file_rahasia, [drive.SCOPE])
    return alur.run_local_server(
        port=0, prompt="consent", access_type="offline",
        authorization_prompt_message="Membuka peramban untuk meminta izin Google...",
        success_message="Izin diterima. Halaman ini boleh ditutup.")


def _di_dalam(penuh, folder):
    try:
        return os.path.commonpath([os.path.realpath(penuh), os.path.realpath(folder)]) \
            == os.path.realpath(folder)
    except ValueError:                      # beda drive di Windows
        return False


def _folder_induk(d, lama):
    """Pakai lagi folder dari login sebelumnya bila akunnya sama."""
    if lama:
        try:
            if not d.info(lama)["trashed"]:
                return lama
        except drive.TidakAda:
            pass
    baru = d.id_baru()
    d.buat_folder(baru, "SIPANTAS", None)
    return baru


def main(argv=None):
    p = argparse.ArgumentParser(prog="drive_masuk", description="Login Google Drive untuk SIPANTAS.")
    p.add_argument("--rahasia", default=os.path.join(FOLDER, "client_secret.json"))
    p.add_argument("--hasil", default=os.path.join(FOLDER, "drive.env"))
    a = p.parse_args(argv)
    if _di_dalam(a.hasil, jalur.AKAR):
        print("File hasil tidak boleh di dalam folder aplikasi, supaya tidak ikut ke git.")
        return 1
    if not os.path.isfile(a.rahasia):
        print(f"Tidak ada: {a.rahasia}")
        return 1
    try:
        kred = minta_izin(a.rahasia)
        if not kred.refresh_token:
            print("Google tidak memberi refresh token. Ulangi perintah ini.")
            return 1
        d = drive.dari_kredensial(kred)
        email = d.email()
        induk = _folder_induk(d, konfigurasi._baca_env(a.hasil).get("DRIVE_FOLDER_INDUK"))
    except (drive.Berhenti, drive.Galat) as ex:
        print(f"Gagal: {ex}")
        return 1
    nilai = (kred.client_id, kred.client_secret, kred.refresh_token, induk)
    with os.fdopen(os.open(a.hasil, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w",
                   encoding="utf-8", newline="\n") as fh:
        fh.writelines(f"{n}={v}\n" for n, v in zip(drive.SETELAN, nilai))
    print(f"Berhasil masuk sebagai {email}. Folder SIPANTAS siap di Drive akun itu.")
    print(f"Setelan ditulis ke {a.hasil}. Isinya rahasia.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
