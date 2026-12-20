# -*- coding: utf-8 -*-
"""Satu-satunya tempat yang berbicara dengan Google Drive.

Paket Google baru dimuat saat dibutuhkan, jadi aplikasi tetap jalan tanpanya
selama setelan DRIVE_* kosong.

Hal tentang Drive yang menentukan bentuk modul ini:
- ID file bisa dipesan dulu (files.generateIds), baru filenya diunggah dengan ID
  itu. Unggahan yang diulang dijawab 409, bukan menghasilkan file kembar.
- Nama bukan kunci: dua folder bernama sama boleh berdampingan.
- Scope drive.file hanya melihat file yang dibuat lewat aplikasi ini.
"""
import io

from . import konfigurasi

SCOPE = "https://www.googleapis.com/auth/drive.file"
URL_TOKEN = "https://oauth2.googleapis.com/token"
TIPE_FOLDER = "application/vnd.google-apps.folder"
SETELAN = ("DRIVE_CLIENT_ID", "DRIVE_CLIENT_SECRET", "DRIVE_REFRESH_TOKEN",
           "DRIVE_FOLDER_INDUK")
ULANG = 4                        # ulangan untuk 429/5xx, jedanya menaik
BATAS_WAKTU = 60                 # detik
SEKALI_KIRIM = 5 * 1024 * 1024   # di atas ini diunggah bertahap


class Galat(Exception):
    """Satu file gagal; yang lain masih layak dicoba."""


class TidakAda(Galat):
    """File atau foldernya tidak ada (404)."""


class SudahAda(Galat):
    """ID itu sudah dipakai (409): unggahan sebelumnya ternyata sampai."""


class Berhenti(Exception):
    """Tidak ada gunanya meneruskan: token ditolak, kuota penuh, jaringan putus."""


def aktif():
    return all(konfigurasi.ambil(n).strip() for n in SETELAN)


def folder_induk():
    return konfigurasi.ambil("DRIVE_FOLDER_INDUK").strip()


def terjemahkan(galat):
    """HttpError dari Google -> galat di atas."""
    kode = int(galat.resp.status)
    alasan = ""
    for rinci in getattr(galat, "error_details", None) or []:
        if isinstance(rinci, dict):
            alasan = alasan or rinci.get("reason", "")
    if kode == 404:
        return TidakAda("tidak ada di Drive")
    if kode == 409:
        return SudahAda("ID sudah dipakai")
    if kode == 401:
        return Berhenti("token Drive ditolak; jalankan drive_masuk lagi")
    if alasan == "storageQuotaExceeded":
        return Berhenti("ruang Google Drive penuh")
    if kode == 429 or kode >= 500 or "imitExceeded" in alasan:
        return Berhenti(f"Google sedang membatasi atau terganggu ({kode})")
    if alasan in ("accessNotConfigured", "SERVICE_DISABLED"):
        return Berhenti("Google Drive API belum aktif di project-nya")
    return Galat(f"ditolak Drive ({kode} {alasan})".rstrip(" )") + ")")


def sambung(batas_waktu=BATAS_WAKTU, ulang=ULANG):
    """Drive menurut setelan. Objeknya tidak aman dipakai beberapa utas sekaligus.
    Pembaca di web memakai batas waktu pendek tanpa ulangan, supaya utasnya
    tidak tertahan lama saat Google terganggu."""
    if not aktif():
        raise Berhenti("setelan DRIVE_* belum lengkap")
    from google.oauth2.credentials import Credentials
    return dari_kredensial(Credentials(
        None, refresh_token=konfigurasi.ambil("DRIVE_REFRESH_TOKEN").strip(),
        client_id=konfigurasi.ambil("DRIVE_CLIENT_ID").strip(),
        client_secret=konfigurasi.ambil("DRIVE_CLIENT_SECRET").strip(),
        token_uri=URL_TOKEN, scopes=[SCOPE]), batas_waktu=batas_waktu, ulang=ulang)


def dari_kredensial(kredensial, batas_waktu=BATAS_WAKTU, ulang=ULANG):
    import google_auth_httplib2
    import httplib2
    return Drive(google_auth_httplib2.AuthorizedHttp(
        kredensial, http=httplib2.Http(timeout=batas_waktu)), ulang=ulang)


class Drive:
    def __init__(self, http, ulang=ULANG):
        from googleapiclient.discovery import build
        self._ulang = ulang
        # static_discovery: daftar rutenya dari paket, bukan diunduh tiap kali.
        self._f = build("drive", "v3", http=http, static_discovery=True, cache_discovery=False)

    def _jalankan(self, permintaan):
        import httplib2
        from google.auth.exceptions import GoogleAuthError, RefreshError
        from googleapiclient.errors import HttpError
        try:
            return permintaan.execute(num_retries=self._ulang)
        except HttpError as ex:
            raise terjemahkan(ex) from None
        except RefreshError:
            raise Berhenti("token Drive ditolak; jalankan drive_masuk lagi") from None
        except (OSError, httplib2.HttpLib2Error, GoogleAuthError) as ex:
            raise Berhenti(f"Google tidak terjangkau ({type(ex).__name__})") from None

    def id_baru(self):
        return self._jalankan(self._f.files().generateIds(count=1, space="drive"))["ids"][0]

    def buat_folder(self, fid, nama, induk):
        badan = {"id": fid, "name": nama, "mimeType": TIPE_FOLDER}
        if induk:
            badan["parents"] = [induk]
        self._jalankan(self._f.files().create(body=badan, fields="id"))

    def unggah(self, fid, nama, induk, isi, tipe):
        from googleapiclient.http import MediaIoBaseUpload
        media = MediaIoBaseUpload(io.BytesIO(isi), mimetype=tipe,
                                  resumable=len(isi) > SEKALI_KIRIM)
        self._jalankan(self._f.files().create(
            body={"id": fid, "name": nama, "parents": [induk]}, media_body=media, fields="id"))

    def info(self, fid):
        """`trashed` juga benar bila yang dibuang adalah folder di atasnya."""
        r = self._jalankan(self._f.files().get(fileId=fid, fields="md5Checksum,trashed"))
        return {"md5": r.get("md5Checksum"), "trashed": bool(r.get("trashed"))}

    def pindah(self, fid, nama, induk):
        lama = self._jalankan(self._f.files().get(fileId=fid, fields="parents")).get("parents", [])
        ubah = {}
        if lama != [induk]:
            ubah = {"addParents": induk, "removeParents": ",".join(x for x in lama if x != induk)}
        self._jalankan(self._f.files().update(fileId=fid, body={"name": nama}, fields="id", **ubah))

    def unduh(self, fid):
        """Isi file. Foto lapangan cukup kecil untuk dibaca sekaligus."""
        return self._jalankan(self._f.files().get_media(fileId=fid))

    def daftar(self):
        """Semua file dan folder yang terlihat aplikasi ini, termasuk yang di Sampah.
        Dengan scope drive.file itu hanya yang dibuat aplikasi ini sendiri."""
        hasil, halaman = [], None
        while True:
            r = self._jalankan(self._f.files().list(
                spaces="drive", pageSize=1000, pageToken=halaman,
                fields="nextPageToken,files(id,name,mimeType,md5Checksum,parents,trashed)"))
            for f in r.get("files", []):
                hasil.append({"id": f["id"], "nama": f.get("name", ""),
                              "induk": (f.get("parents") or [None])[0],
                              "folder": f.get("mimeType") == TIPE_FOLDER,
                              "trashed": bool(f.get("trashed")), "md5": f.get("md5Checksum")})
            halaman = r.get("nextPageToken")
            if not halaman:
                return hasil

    def buang(self, fid):
        """Ke Sampah; Google menghapusnya sendiri sesudah 30 hari."""
        self._jalankan(self._f.files().update(fileId=fid, body={"trashed": True}, fields="id"))

    def email(self):
        return self._jalankan(self._f.about().get(fields="user(emailAddress)"))["user"]["emailAddress"]
