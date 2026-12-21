# -*- coding: utf-8 -*-
"""Koreksi dokumen oleh Koorsub lewat HP.

Petugas menekan Siap koreksi: BAP, Risalah, dan SK (SK hanya bila kesimpulan
Risalah "dikabulkan", sama dengan Cetak semua) dirakit tanpa nomor, diubah ke
PDF, dan dibekukan sebagai satu putaran. Koorsub mengambilnya lewat API HP,
mencoret di HP, lalu menjawab setuju atau perbaikan dengan PDF koreksinya.

PDF yang dibekukan sengaja tidak dirakit ulang: coretan Koorsub harus jatuh di
dokumen yang sama dengan yang dilihatnya. Semua file tinggal di folder
koreksi/ server ini dan tidak pernah dikirim ke Google Drive (berisi NIK dan
data pemohon).
"""
import os
import secrets
import tempfile

from . import db, jalur as _jalur
from .dokumen import konteks, pdf, terbitkan

DIR_KOREKSI = _jalur.KOREKSI
MAKS_KOMENTAR = 2000
MAKS_PDF = 50 * 1024 * 1024
HASIL = ("setuju", "perbaikan")
LABEL_STATUS = {"menunggu": "Menunggu", "setuju": "Disetujui",
                "perbaikan": "Perlu perbaikan", "batal": "Dibatalkan"}
JUDUL = {"bap": "BAP", "risalah": "Risalah", "sk": "SK"}


def jalur(nama_file):
    return os.path.join(DIR_KOREKSI, os.path.basename(nama_file))


def _ke_pdf(jalur_docx):
    """Isi PDF dari satu DOCX. PDF singgahan di folder pratinjau langsung dibuang:
    salinan yang dipakai hanya yang dibekukan di folder koreksi."""
    hasil = pdf.ke_pdf(jalur_docx, paksa=True)
    try:
        with open(hasil, "rb") as fh:
            return fh.read()
    finally:
        try:
            os.remove(hasil)
        except OSError:
            pass


def _tulis(nama_file, isi):
    os.makedirs(DIR_KOREKSI, exist_ok=True)
    tujuan = jalur(nama_file)
    sementara = tujuan + ".sementara"
    with open(sementara, "wb") as fh:
        fh.write(isi)
    os.replace(sementara, tujuan)


def _buang(nama_file):
    try:
        os.remove(jalur(nama_file))
    except OSError:
        pass


def jenis_putaran(k, berkas_id):
    d = konteks.muat(k, berkas_id)
    if d is None:
        raise ValueError("Berkas tidak ditemukan.")
    urutan = ["bap", "risalah"]
    if (d["risalah"].get("kesimpulan") or "dikabulkan") == "dikabulkan":
        urutan.append("sk")
    return urutan


def muat(k, kid):
    r = k.execute("SELECT * FROM koreksi WHERE id=?", (kid,)).fetchone()
    return dict(r) if r else None


def buat_putaran(k, berkas_id, pengguna_id):
    """Rakit dan bekukan satu putaran. Semua dokumen atau tidak sama sekali:
    satu yang gagal membatalkan seluruhnya, dan putaran lama tetap menunggu."""
    jenis = jenis_putaran(k, berkas_id)
    isi = {}
    with tempfile.TemporaryDirectory(prefix="koreksi-") as sementara:
        for j in jenis:
            docx = os.path.join(sementara, f"koreksi-{berkas_id}-{j}-{secrets.token_hex(4)}.docx")
            try:
                terbitkan.rakit(k, berkas_id, j, tujuan=docx)
                isi[j] = _ke_pdf(docx)
            except Exception as ex:                                  # noqa: BLE001
                raise ValueError(f"{JUDUL[j]} belum bisa dibuat: {ex}") from ex

    r = k.execute("SELECT MAX(putaran) AS n FROM koreksi WHERE berkas_id=?", (berkas_id,)).fetchone()
    putaran = (r["n"] or 0) + 1
    ditulis, ids = [], []
    try:
        k.execute("UPDATE koreksi SET status='batal' WHERE berkas_id=? AND status='menunggu'",
                  (berkas_id,))
        for j in jenis:
            nama = f"{berkas_id}-{putaran}-{j}.pdf"
            _tulis(nama, isi[j])
            ditulis.append(nama)
            ids.append(db.sisip_id(
                k, "INSERT INTO koreksi (berkas_id,putaran,jenis,file_pdf,dibuat_oleh,dibuat_pada) "
                   "VALUES (?,?,?,?,?,?)", (berkas_id, putaran, j, nama, pengguna_id, db.sekarang())))
        k.execute("UPDATE berkas SET status='diperiksa' WHERE id=?", (berkas_id,))
        k.commit()
    except Exception:
        k.rollback()
        for nama in ditulis:
            _buang(nama)
        raise
    return [muat(k, i) for i in ids]


def menunggu(k):
    """Dokumen yang menunggu Koorsub, yang paling lama dulu."""
    return [dict(r) for r in k.execute(
        "SELECT kr.id, kr.berkas_id, b.nomor_berkas, kr.jenis, kr.putaran, kr.dibuat_pada, "
        "(SELECT p.nama FROM pihak p WHERE p.berkas_id=kr.berkas_id "
        " AND p.peran IN ('penerima_hak','pemohon') ORDER BY p.urut LIMIT 1) AS nama_pemohon "
        "FROM koreksi kr JOIN berkas b ON b.id=kr.berkas_id "
        "WHERE kr.status='menunggu' ORDER BY kr.id")]


def _isi_file(nama_file):
    try:
        with open(jalur(nama_file), "rb") as fh:
            return fh.read()
    except OSError:
        return None


def _sama(r, hasil, komentar, isi_pdf):
    """Kiriman ulang yang persis sama: hasil, komentar, dan isi PDF-nya."""
    if r["status"] != hasil or (r["komentar"] or "") != (komentar.strip() or ""):
        return False
    if not r["file_koreksi"] or not isi_pdf:
        return not r["file_koreksi"] and not isi_pdf
    return _isi_file(r["file_koreksi"]) == isi_pdf


def jawab(k, kid, pengguna_id, hasil, komentar, isi_pdf):
    """Simpan jawaban Koorsub. Aman diulang: jawaban yang sama untuk dokumen yang
    sudah dijawab dikembalikan apa adanya. Galat: ValueError berisi kode API."""
    if hasil not in HASIL or not isinstance(komentar, str) or len(komentar) > MAKS_KOMENTAR:
        raise ValueError("permintaan_salah")
    isi_pdf = isi_pdf or None
    if hasil == "perbaikan" and not isi_pdf:
        raise ValueError("permintaan_salah")
    if isi_pdf is not None and len(isi_pdf) > MAKS_PDF:
        raise ValueError("terlalu_besar")
    if isi_pdf is not None and not isi_pdf.startswith(b"%PDF"):
        raise ValueError("pdf_rusak")
    r = muat(k, kid)
    if r is None:
        raise ValueError("tidak_ada")

    def sudah(r):
        if r["status"] == "batal":
            raise ValueError("dibatalkan")
        if _sama(r, hasil, komentar, isi_pdf):
            return r
        raise ValueError("sudah_diperiksa")

    if r["status"] != "menunggu":
        return sudah(r)
    # Nama unik per permintaan: dua jawaban serentak tidak boleh saling menimpa
    # file. Yang kalah di UPDATE membuang filenya sendiri.
    nama = f"{kid}-koreksi-{secrets.token_hex(6)}.pdf" if isi_pdf else None
    try:
        if nama:
            _tulis(nama, isi_pdf)
        c = k.execute("UPDATE koreksi SET status=?, komentar=?, file_koreksi=?, diperiksa_oleh=?, "
                      "diperiksa_pada=? WHERE id=? AND status='menunggu'",
                      (hasil, komentar.strip() or None, nama, pengguna_id, db.sekarang(), kid))
        k.commit()
    except Exception:
        k.rollback()
        if nama:
            _buang(nama)
        raise
    if c.rowcount == 0:                  # didahului permintaan lain di antara baca dan tulis
        if nama:
            _buang(nama)
        return sudah(muat(k, kid))
    return muat(k, kid)


def hapus_semua(k, berkas_id):
    """Buang file seluruh putaran satu berkas; dipanggil sebelum berkasnya dihapus
    (barisnya ikut terhapus CASCADE, filenya tidak)."""
    for r in k.execute("SELECT file_pdf, file_koreksi FROM koreksi WHERE berkas_id=?", (berkas_id,)):
        for nama in (r["file_pdf"], r["file_koreksi"]):
            if nama:
                _buang(nama)


def riwayat(k, berkas_id):
    """Semua putaran satu berkas, terbaru dulu, dengan nama pemeriksanya."""
    return [dict(r) for r in k.execute(
        "SELECT kr.*, pg.nama AS nama_pemeriksa FROM koreksi kr "
        "LEFT JOIN pengguna pg ON pg.id=kr.diperiksa_oleh "
        "WHERE kr.berkas_id=? ORDER BY kr.putaran DESC, kr.id", (berkas_id,))]
