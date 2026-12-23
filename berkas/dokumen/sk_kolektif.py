# -*- coding: utf-8 -*-
"""SK kolektif: satu konsep Keputusan Pemberian Hak Milik untuk banyak bidang.

Dipakai kegiatan massal (mis. Lintas Sektor/MBR): petugas mencentang berkas
di daftar, mengisi data kegiatan, lalu mengunduh satu ZIP: DOCX berisi SK dan
lampiran satu baris per bidang (template `templates/sk_kolektif.docx`), dan
XLSX berisi lampiran yang sama supaya mudah diolah.

Sengaja KONSEP: nomor urut SK dikosongkan untuk ditulis di Word, tidak ada
yang ditulis ke basis data, dan dokumennya tidak diarsipkan, jadi boleh
diunduh berulang kali. Syaratnya: minimal dua berkas, semuanya Hak Milik, dan
semuanya terletak di satu desa (bunyi SK menyebut satu desa).
"""
import datetime as dt
import io
import re

from . import docxgen, konteks, lampiran_excel, templat
from .. import util

JENIS = "sk_kolektif"

# Lampiran Excel: (judul, kunci _baris, lebar), sama dengan tabel di templatenya
KOLOM = (
    ("NO.", None, 5),
    ("NAMA", "nama", 20),
    ("NIK", "nik", 19),
    ("TANGGAL LAHIR", "tanggal_lahir", 12),
    ("PEKERJAAN", "pekerjaan", 14),
    ("ALAMAT", "alamat", 22),
    ("ALAS HAK", "alas_hak", 24),
    ("LUAS (m2)", "luas_angka", 9),
    ("NOMOR DAN TANGGAL PETA BIDANG TANAH", "pbt", 18),
    ("NIB", "nib", 17),
    ("PENGGUNAAN TANAH (EKSISTING)", "penggunaan_sekarang", 16),
    ("RTRW", "rtrw", 18),
    ("PENGGUNAAN TANAH YANG DIBERIKAN", "penggunaan_diberikan", 16),
    ("NOMOR DAN TANGGAL RISALAH", "risalah", 18),
)

# ---------------------------------------------------------------- alas hak
_AWAL_SURAT = (r"Surat|Akta|Sertipikat|Sertifikat|Kutipan|Keterangan|Berita\s+Acara|"
               r"Putusan|Penetapan|Girik|Letter|SKT|SPPT|Kwitansi|Kuitansi")
_JENIS = re.compile(rf"\b((?:{_AWAL_SURAT})\b.*?)"
                    r"(?=\s+(?:Nomor|Nomer|No\b)|\s+(?:tanggal|tgl)\b|\s*[;,]|\s*$)", re.I)
_NOMOR = re.compile(r"\b(?:Nomor|Nomer|No)\b\.?\s*:?\s*([^\s,;]+)", re.I)
_TANGGAL = re.compile(r"\b(?:tanggal|tgl)\b\.?\s*:?\s*"
                      r"(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})", re.I)


def alas_hak(riwayat):
    """Jenis surat, nomor, dan tanggal dari riwayat perolehan TERAKHIR.

    Dibaca dari dokumen buktinya, atau dari uraiannya bila bukti kosong.
    Kalau ada kata "berdasarkan", yang dibaca bagian sesudahnya.
    "... berdasarkan Akta Hibah No. 12/2010 tgl. 5 Maret 2010"
        -> "Akta Hibah Nomor 12/2010 tanggal 5 Maret 2010".
    Tidak ada nama surat yang dikenal -> "" (kolomnya diisi tangan).
    """
    if not riwayat:
        return ""
    r = riwayat[-1]
    teks = (r.get("dokumen_bukti") or "").strip() or (r.get("uraian") or "")
    teks = re.sub(r"\s+", " ", teks).strip()
    dasar = list(re.finditer(r"\bberdasarkan\b", teks, re.I))
    if dasar:
        teks = teks[dasar[-1].end():]
    m = _JENIS.search(teks)
    if not m:
        return ""
    hasil = [m.group(1).strip()]
    sisa = teks[m.end():]
    n = _NOMOR.search(sisa)
    if n:
        hasil.append("Nomor " + n.group(1).rstrip(".;,"))
    t = _TANGGAL.search(sisa)
    if t:
        hasil.append("tanggal " + t.group(1))
    return " ".join(hasil)


def tanggal_lahir(ttl):
    """Kolom ttl menyimpan "Tempat, tanggal": ambil bagian sesudah koma terakhir."""
    ttl = (ttl or "").strip()
    return ttl.rsplit(",", 1)[-1].strip() if ttl else ""


# ---------------------------------------------------------------- periksa
def periksa(k, ids):
    """Pesan galat untuk berkas yang dicentang; kosong berarti boleh dirakit.
    Hak lihatnya diperiksa rute (izin.pastikan_lihat) sebelum ini."""
    if len(ids) < 2:
        return ["Centang minimal dua berkas untuk SK kolektif."]
    tanya = ",".join("?" * len(ids))
    baris = [dict(r) for r in k.execute(f"""
        SELECT b.id, b.jenis_hak_dimohon AS hak, t.desa_id, d.nama AS desa
        FROM berkas b
        LEFT JOIN bidang_tanah t ON t.berkas_id=b.id
        LEFT JOIN ref_desa d ON d.id=t.desa_id
        WHERE b.id IN ({tanya}) ORDER BY b.id""", list(ids))]
    galat = []
    bukan_hm = [f"{b['id']:04d} ({b['hak'] or 'kosong'})" for b in baris if b["hak"] != "HM"]
    if bukan_hm:
        galat.append("SK kolektif hanya untuk Hak Milik: berkas " + ", ".join(bukan_hm) + ".")
    tanpa_desa = [f"{b['id']:04d}" for b in baris if not b["desa_id"]]
    if tanpa_desa:
        galat.append("Letak tanah belum diisi: berkas " + ", ".join(tanpa_desa) + ".")
    desa = {b["desa_id"] for b in baris if b["desa_id"]}
    if len(desa) > 1:
        galat.append("Semua berkas harus terletak di satu desa: " +
                     ", ".join(f"{b['id']:04d} {b['desa']}" for b in baris if b["desa_id"]) + ".")
    return galat


# ---------------------------------------------------------------- konteks
def _gabung(nomor, tanggal):
    nomor, tanggal = (nomor or "").strip(), (tanggal or "").strip()
    if nomor and tanggal:
        return f"{nomor} tanggal {tanggal}"
    return nomor or tanggal


def _tanggal_isian(s):
    """Isian <input type=date> -> "16 November 2026"; teks lain dibiarkan."""
    s = (s or "").strip()
    return util.tanggal_panjang(s) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else s


def _terbilang_isian(s):
    s = (s or "").strip()
    return util.terbilang(int(s)) if s.isdigit() else ""


def _baris(c, d):
    t = d["tanah"]
    return {
        "nama": (c.get("nama_penerima") or "").upper(),
        "nik": c.get("nik_penerima") or "",
        "tanggal_lahir": tanggal_lahir(c.get("ttl_penerima")),
        "pekerjaan": c.get("pekerjaan_penerima") or "",
        "alamat": c.get("alamat_penerima") or "",
        "alas_hak": alas_hak(c.get("riwayat") or []),
        "luas": util.format_angka(t["luas_pbt"]) if t.get("luas_pbt") else "",
        "luas_angka": t.get("luas_pbt") or "",
        "pbt": _gabung(c.get("nomor_pbt"), c.get("tanggal_pbt")),
        "nib": c.get("nib") or "",
        "penggunaan_sekarang": c.get("penggunaan_sekarang") or "",
        "rtrw": c.get("rtrw") or "",
        "penggunaan_diberikan": c.get("rencana_penggunaan") or "",
        "risalah": _gabung(c.get("nomor_risalah"), c.get("tgl_risalah")),
    }


def _pengaturan(k):
    return {r["kunci"]: r["nilai"] for r in k.execute("SELECT kunci,nilai FROM pengaturan")}


def konteks_dari(k, ids, isian, hari_ini=None):
    """Konteks template untuk berkas `ids` (sudah lolos periksa), urut nomor berkas."""
    hari_ini = hari_ini or dt.date.today()
    bidang, tgl_mohon = [], []
    pertama = None
    for bid in sorted(ids):
        c, d = konteks.bangun(k, bid)
        pertama = pertama or c
        bidang.append(_baris(c, d))
        if d.get("tanggal_permohonan"):
            tgl_mohon.append(str(d["tanggal_permohonan"]))
    tgl_mohon_isian = (isian.get("tanggal_permohonan") or "").strip()
    p = _pengaturan(k)
    jenis_desa = pertama.get("jenis_desa") or "Desa"
    return {
        "nama_pertama": pertama.get("nama_penerima") or "",
        "nama_pertama_kapital": (pertama.get("nama_penerima") or "").upper(),
        "jumlah_bidang": len(bidang),
        "jumlah_terbilang": util.terbilang(len(bidang)).upper(),
        "jenis_desa": jenis_desa,
        "jenis_desa_kapital": jenis_desa.upper(),
        "nama_desa": pertama.get("nama_desa") or "",
        "nama_desa_kapital": (pertama.get("nama_desa") or "").upper(),
        "kecamatan": pertama.get("kecamatan") or "",
        "kecamatan_kapital": (pertama.get("kecamatan") or "").upper(),
        "tanggal_permohonan": (_tanggal_isian(tgl_mohon_isian) if tgl_mohon_isian else
                               util.tanggal_panjang(min(tgl_mohon)) if tgl_mohon else ""),
        "kegiatan": (isian.get("kegiatan") or "").strip(),
        "tahun_kegiatan": (isian.get("tahun_kegiatan") or "").strip() or str(hari_ini.year),
        "nomor_sk_cpcl": (isian.get("nomor_sk_cpcl") or "").strip(),
        "tanggal_sk_cpcl": _tanggal_isian(isian.get("tanggal_sk_cpcl")),
        "jumlah_cpcl": (isian.get("jumlah_cpcl") or "").strip(),
        "jumlah_cpcl_terbilang": _terbilang_isian(isian.get("jumlah_cpcl")),
        "kantor_kode": p.get("kantor_kode", ""),
        "bulan_romawi": util.bulan_romawi(hari_ini),
        "tahun": hari_ini.year,
        "bulan_tahun": f"{util.BULAN[hari_ini.month - 1]} {hari_ini.year}",
        "kepala_kantor_nama": p.get("kepala_kantor_nama", ""),
        "kepala_kantor_nip": p.get("kepala_kantor_nip", ""),
        "bidang": bidang,
    }


def contoh():
    """Konteks rekaan untuk halaman Template: mengenali penanda dan menguji
    rakitan template yang baru diunggah, tanpa bergantung pada data berkas."""
    baris = {"nama": "RUSTAM", "nik": "7503000000000001", "tanggal_lahir": "12-05-1970",
             "pekerjaan": "Petani", "alamat": "Desa Mamungaa Timur",
             "alas_hak": "Surat Keterangan Waris Nomor 3/SKW/1990 tanggal 12-05-1990",
             "luas": "350", "pbt": "12/2026 tanggal 10 November 2026", "nib": "23010000001",
             "penggunaan_sekarang": "Rumah tinggal", "rtrw": "Kawasan permukiman",
             "penggunaan_diberikan": "Pemukiman", "risalah": "40/2026 tanggal 25 November 2026"}
    return {
        "nama_pertama": "Rustam", "nama_pertama_kapital": "RUSTAM",
        "jumlah_bidang": 5, "jumlah_terbilang": "LIMA",
        "jenis_desa": "Desa", "jenis_desa_kapital": "DESA",
        "nama_desa": "Mamungaa Timur", "nama_desa_kapital": "MAMUNGAA TIMUR",
        "kecamatan": "Bulawa", "kecamatan_kapital": "BULAWA",
        "tanggal_permohonan": "19 November 2026",
        "kegiatan": "Lintas Sektor (Masyarakat Berpenghasilan Rendah)", "tahun_kegiatan": "2026",
        "nomor_sk_cpcl": "183/SK-75.03.HP.01.02/XI/2026", "tanggal_sk_cpcl": "16 November 2026",
        "jumlah_cpcl": "71", "jumlah_cpcl_terbilang": "tujuh puluh satu",
        "kantor_kode": "BPN-75.03", "bulan_romawi": "XII", "tahun": 2026,
        "bulan_tahun": "Desember 2026",
        "kepala_kantor_nama": "ILKHAM MOODUTO, S.H", "kepala_kantor_nip": "19821006 200604 1 002",
        "bidang": [baris],
    }


def lampiran(c):
    # nomor urut dan tanggalnya kosong, sama dengan lampiran di templatenya
    return lampiran_excel.buat(
        [("LAMPIRAN", "KEPUTUSAN KEPALA KANTOR PERTANAHAN KABUPATEN BONE BOLANGO"),
         ("NOMOR", f"     /HM/{c['kantor_kode']}/{c['bulan_romawi']}/{c['tahun']}"),
         ("TANGGAL", f"     {c['bulan_tahun']}")], KOLOM, c["bidang"])


def rakit(k, ids, isian):
    """(ZIP berisi SK DOCX dan lampiran XLSX dalam BytesIO, nama berkas unduhan)."""
    c = konteks_dari(k, ids, isian)
    sk = io.BytesIO()
    docxgen.render(templat.jalur(JENIS), c, sk)
    pokok = re.sub(r'[\\/:*?"<>|]', "-",
                   f"{c['nama_desa'] or 'tanpa desa'} - {c['jumlah_bidang']} bidang")
    return lampiran_excel.kemas([
        (f"SK kolektif - {pokok}.docx", sk.getvalue()),
        (f"Lampiran SK kolektif - {pokok}.xlsx", lampiran(c)),
    ]), f"SK kolektif - {pokok}.zip"
