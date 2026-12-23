# -*- coding: utf-8 -*-
"""Risalah kolektif: satu Risalah Panitia A untuk banyak bidang.

Pasangan SK kolektif (sk_kolektif.py) dan dirakit dengan cara yang sama: berkas
dicentang di daftar, lalu diunduh satu ZIP berisi risalahnya (DOCX, template
`templates/risalah_kolektif.docx`) dan lampirannya (XLSX, satu baris per bidang)
yang mudah diatur di Excel. Nomor kolom lampiran dirujuk naskah risalah, jadi
urutan KOLOM tidak boleh berubah tanpa menyesuaikan naskahnya.

Sengaja KONSEP: tidak ada yang ditulis ke basis data atau diarsipkan. Syaratnya:
minimal dua berkas di satu desa, jenis hak dan rekomendasi haknya sama (Hak
Milik atau Hak Pakai), dan susunan panitianya sama.
"""
import io
import re

from . import docxgen, konteks, lampiran_excel, sk_kolektif, templat
from .. import util

JENIS = "risalah_kolektif"
HAK = {"HM": "Hak Milik", "HP": "Hak Pakai"}
# Lampiran: (judul, kunci _baris, lebar). Urutannya = nomor kolom di naskah.
KOLOM = (
    ("NO.", None, 5),
    ("NAMA", "nama", 18),
    ("NIK", "nik", 19),
    ("TANGGAL LAHIR", "tanggal_lahir", 12),
    ("KEWARGA- NEGARAAN", "kewarganegaraan", 13),
    ("PEKERJAAN", "pekerjaan", 13),
    ("ALAMAT", "alamat", 18),
    ("DASAR PEROLEHAN/ PENGUASAAN TANAH", "perolehan", 20),
    ("LUAS (m²)", "luas", 9),
    ("NOMOR DAN TANGGAL PETA BIDANG TANAH", "pbt", 16),
    ("NIB", "nib", 17),
    ("PENGGUNAAN TANAH SAAT INI", "penggunaan_sekarang", 14),
    ("RENCANA PENGGUNAAN TANAH", "rencana_penggunaan", 14),
    ("LETAK DAN BATAS-BATAS", "letak_batas", 22),
    ("JENIS TANAH", "jenis_tanah", 12),
    ("ZONASI RTRW", "rtrw", 16),
    ("REKOMENDASI PENGGUNAAN TANAH", "penggunaan_rekomendasi", 17),
    ("REKOMENDASI HAK ATAS TANAH", "hak_rekomendasi", 17),
)
KOSONG = "…………"           # tanggal yang belum ada, diisi tangan di Word

# Kawasan yang menurut naskah risalah hanya dapat diberi hak berjangka waktu.
# «Perlindungan Lahan Pertanian Pangan» bukan kawasan lindung.
_LINDUNG = re.compile(r"kawasan\s+(?:hutan\s+)?lindung|fungsi\s+lindung|"
                      r"perlindungan\s+setempat|sempadan", re.I)
_PERTANIAN = re.compile(r"\b(?:sawah|kebun|perkebunan|ladang|tegalan|pertanian|"
                        r"tambak|kolam)\b", re.I)
_BUKAN_PERTANIAN = re.compile(r"non[\s-]*pertanian|\b(?:rumah|hunian|permukiman|pemukiman|perumahan|"
                              r"pekarangan|toko|ruko|kios|warung|kantor|gudang|usaha|"
                              r"bangunan|tempat\s+tinggal)\b", re.I)


# ---------------------------------------------------------------- unsur
def kawasan_lindung(rtrw):
    return bool(_LINDUNG.search(rtrw or ""))


def jenis_tanah(tulis, penggunaan):
    """Kolom 15. Isian petugas didahulukan; kalau kosong dibaca dari penggunaan
    saat ini. Yang campuran atau tidak dikenal dikosongkan untuk diisi tangan."""
    if (tulis or "").strip():
        return tulis.strip()
    bukan = bool(_BUKAN_PERTANIAN.search(penggunaan or ""))
    tani = bool(_PERTANIAN.search(re.sub(r"non[\s-]*pertanian", "", penggunaan or "", flags=re.I)))
    if tani == bukan:
        return ""
    return "Pertanian" if tani else "Non Pertanian"


def gabung_nomor(daftar):
    """Nomor risalah tiap berkas -> satu nomor: 62/2024 … 65/2024 menjadi
    "62 s.d. 65 / 2024". Ada yang kosong atau tak seragam -> "" (diisi tangan)."""
    daftar = [(x or "").strip() for x in daftar]
    if not daftar or not all(daftar):
        return ""
    if len(set(daftar)) == 1:
        return daftar[0]
    urai = [re.fullmatch(r"(\d+)\s*(/.*)", x) for x in daftar]
    if not all(urai) or len({re.sub(r"\s", "", m.group(2)) for m in urai}) > 1:
        return ""
    angka = sorted({int(m.group(1)) for m in urai})
    ekor = " / " + urai[0].group(2)[1:].strip()
    if len(angka) == 1:
        return f"{angka[0]}{ekor}"
    if angka[-1] - angka[0] == len(angka) - 1:
        return f"{angka[0]} s.d. {angka[-1]}{ekor}"
    return ", ".join(str(a) for a in angka[:-1]) + f" dan {angka[-1]}{ekor}"


def _sebut_baris(nomor):
    """[1, 3, 4] -> "1, 3 dan 4"."""
    s = [str(n) for n in nomor]
    return s[0] if len(s) == 1 else ", ".join(s[:-1]) + " dan " + s[-1]


# ---------------------------------------------------------------- periksa
def periksa(k, ids):
    """Pesan galat untuk berkas yang dicentang; kosong berarti boleh dirakit.
    Hak lihatnya diperiksa rute (izin.pastikan_lihat) sebelum ini."""
    if len(ids) < 2:
        return ["Centang minimal dua berkas untuk risalah kolektif."]
    tanya = ",".join("?" * len(ids))
    baris = [dict(r) for r in k.execute(f"""
        SELECT b.id, b.jenis_hak_dimohon AS hak,
               COALESCE(NULLIF(b.jenis_hak_rekomendasi,''), b.jenis_hak_dimohon) AS rekomendasi,
               t.desa_id, d.nama AS desa, t.rtrw, t.rtrw_2, p.panitia_id
        FROM berkas b
        LEFT JOIN bidang_tanah t ON t.berkas_id=b.id
        LEFT JOIN ref_desa d ON d.id=t.desa_id
        LEFT JOIN pemeriksaan p ON p.berkas_id=b.id
        WHERE b.id IN ({tanya}) ORDER BY b.id""", list(ids))]

    def sebut(pilih, isi=None):
        return ", ".join(f"{b['id']:04d}" + (f" ({isi(b)})" if isi else "")
                         for b in baris if pilih(b))

    galat = []
    lain = sebut(lambda b: b["hak"] not in HAK or b["rekomendasi"] not in HAK,
                 lambda b: b["hak"] if b["hak"] not in HAK else b["rekomendasi"])
    if lain:
        galat.append(f"Risalah kolektif hanya untuk Hak Milik atau Hak Pakai: berkas {lain}.")
    elif len({(b["hak"], b["rekomendasi"]) for b in baris}) > 1:
        galat.append("Jenis hak dan rekomendasinya harus sama: " + sebut(
            lambda b: True, lambda b: b["hak"] if b["hak"] == b["rekomendasi"]
            else f"{b['hak']}, rekomendasi {b['rekomendasi']}") + ".")
    tanpa_desa = sebut(lambda b: not b["desa_id"])
    if tanpa_desa:
        galat.append(f"Letak tanah belum diisi: berkas {tanpa_desa}.")
    if len({b["desa_id"] for b in baris if b["desa_id"]}) > 1:
        galat.append("Semua berkas harus terletak di satu desa: " +
                     sebut(lambda b: b["desa_id"], lambda b: b["desa"]) + ".")
    tanpa_panitia = sebut(lambda b: not b["panitia_id"])
    if tanpa_panitia:
        galat.append(f"Susunan panitia belum dipilih: berkas {tanpa_panitia}.")
    if len({b["panitia_id"] for b in baris if b["panitia_id"]}) > 1:
        galat.append("Susunan panitia semua berkas harus sama.")
    # Naskahnya sendiri menyatakan kawasan lindung hanya untuk hak berjangka waktu
    lindung = sebut(lambda b: b["rekomendasi"] == "HM" and
                    kawasan_lindung(f"{b['rtrw'] or ''} {b['rtrw_2'] or ''}"))
    if lindung:
        galat.append("Bidang di kawasan lindung hanya dapat direkomendasikan hak berjangka "
                     f"waktu, bukan Hak Milik: berkas {lindung}.")
    return galat


# ---------------------------------------------------------------- konteks
def _baris(c, d):
    t = d["tanah"]
    penggunaan = c.get("penggunaan_sekarang") or ""
    riwayat = c.get("riwayat") or []
    kode = d.get("jenis_hak_rekomendasi") or d["jenis_hak_dimohon"]
    rekomendasi = HAK.get(kode, "")
    batas = [f"{arah}: {c['batas_' + arah.lower()]}"
             for arah in ("Utara", "Timur", "Selatan", "Barat") if c.get("batas_" + arah.lower())]
    if kode == "HP" and c.get("jangka_tahun"):
        rekomendasi += f" selama {c['jangka_tahun']} ({c['jangka_terbilang']}) tahun"
    return {
        "nama": (c.get("nama_penerima") or "").upper(),
        "nik": c.get("nik_penerima") or "",
        "tanggal_lahir": sk_kolektif.tanggal_lahir(c.get("ttl_penerima")),
        "kewarganegaraan": "" if c.get("badan_hukum") else "Indonesia",
        "pekerjaan": c.get("pekerjaan_penerima") or "",
        "alamat": c.get("alamat_penerima") or "",
        # surat yang tak dikenali: uraian riwayat terakhirnya apa adanya
        "perolehan": (sk_kolektif.alas_hak(riwayat) or
                      (riwayat[-1]["uraian"].strip().rstrip(";.") if riwayat else "")),
        "luas": t.get("luas_pbt") or "",
        "pbt": sk_kolektif._gabung(c.get("nomor_pbt"), c.get("tanggal_pbt")),
        "nib": c.get("nib") or "",
        "penggunaan_sekarang": penggunaan,
        "rencana_penggunaan": c.get("rencana_penggunaan") or "",
        "letak_batas": "\n".join(
            [" ".join(x for x in (c.get("jenis_desa"), c.get("nama_desa")) if x)] + batas),
        "jenis_tanah": jenis_tanah(t.get("jenis_tanah"), penggunaan),
        "rtrw": c.get("rtrw") or "",
        "penggunaan_rekomendasi": c.get("rencana_penggunaan") or "",
        "hak_rekomendasi": rekomendasi,
    }


def _panitia(daftar):
    return [{"nama": a["nama"], "nip": f"NIP. {a['nip']}" if a["nip"] else "",
             "jabatan": a["jabatan"], "selaku": f"selaku {a['peran']}" if a["peran"] else ""}
            for a in daftar]


def _tanda_tangan(panitia):
    """Blok tanda tangan tiga kolom: satu anggota daftar = satu deret."""
    deret = []
    for i in range(0, len(panitia), 3):
        x = {}
        for j in range(3):
            a = panitia[i + j] if i + j < len(panitia) else None
            x[f"jabatan{j + 1}"] = f"{i + j + 1}. {a['jabatan']}" if a else ""
            x[f"selaku{j + 1}"] = a["selaku"].replace("selaku", "Selaku", 1) if a else ""
            x[f"nama{j + 1}"] = a["nama"] if a else ""
            x[f"nip{j + 1}"] = a["nip"] if a else ""
        deret.append(x)
    return deret


def _lindung(bidang):
    """(subjek kalimat, nama kawasan) bidang di kawasan lindung; ("", "") bila tidak ada."""
    kena = [i for i, b in enumerate(bidang, 1) if kawasan_lindung(b["rtrw"])]
    if not kena:
        return "", ""
    kawasan = " dan ".join(dict.fromkeys(bidang[i - 1]["rtrw"] for i in kena))
    subjek = ("bidang-bidang tanah tersebut" if len(kena) == len(bidang) else
              f"bidang tanah nomor urut {_sebut_baris(kena)} dalam lampiran risalah ini")
    return subjek, kawasan


def konteks_dari(k, ids, isian):
    """Konteks template untuk berkas `ids` (sudah lolos periksa), urut nomor berkas."""
    semua = [konteks.bangun(k, bid) for bid in sorted(ids)]
    c, d = semua[0]
    bidang = [_baris(*x) for x in semua]
    tanggal = (isian.get("tanggal_risalah") or "").strip()
    if not tanggal:
        ada = {str(y["risalah"].get("tanggal") or "") for _, y in semua}
        tanggal = ada.pop() if len(ada) == 1 else ""
    panitia = _panitia(c.get("panitia") or [])
    subjek, kawasan = _lindung(bidang)
    return {
        "nomor_risalah": ((isian.get("nomor_risalah") or "").strip() or
                          gabung_nomor(x.get("nomor_risalah") for x, _ in semua) or KOSONG),
        "hari_risalah": util.nama_hari(tanggal) or KOSONG,
        "tgl_risalah_terbilang": util.hari_terbilang(tanggal) or KOSONG,
        "bulan_risalah": util.nama_bulan(tanggal) or KOSONG,
        "tahun_risalah_terbilang": util.tahun_terbilang(tanggal) or KOSONG,
        "tgl_risalah_pendek": util.tanggal_pendek(tanggal) or KOSONG,
        "tgl_risalah": util.tanggal_panjang(tanggal) or KOSONG,
        "nama_pertama": c.get("nama_penerima") or "",
        "jumlah_bidang": len(bidang),
        "nama_hak": HAK[d["jenis_hak_dimohon"]],
        "nama_hak_rekomendasi": HAK[d.get("jenis_hak_rekomendasi") or d["jenis_hak_dimohon"]],
        "jenis_desa": c.get("jenis_desa") or "Desa",
        "nama_desa": c.get("nama_desa") or "",
        "kecamatan": c.get("kecamatan") or "",
        "panitia_nomor_sk": c.get("panitia_nomor_sk") or KOSONG,
        "panitia_tanggal_sk": c.get("panitia_tanggal_sk") or KOSONG,
        "panitia": panitia,
        "ttd": _tanda_tangan(panitia),
        "lindung_subjek": subjek,
        "lindung_kawasan": kawasan,
        "bidang": bidang,
    }


def contoh():
    """Konteks rekaan untuk halaman Template (lihat sk_kolektif.contoh)."""
    panitia = _panitia([
        {"nama": "KETUA PANITIA", "nip": "19800101 200501 1 001", "peran": "Ketua merangkap Anggota",
         "jabatan": "Kepala Seksi Penetapan Hak dan Pendaftaran"},
        {"nama": "ANGGOTA SATU", "nip": "19810101 200501 1 002", "peran": "Anggota",
         "jabatan": "Kepala Seksi Survei dan Pemetaan"},
        {"nama": "ANGGOTA DUA", "nip": "19820101 200501 1 003", "peran": "Anggota",
         "jabatan": "Penata Pertanahan Pertama"},
        {"nama": "SEKRETARIS", "nip": "19830101 200501 1 004",
         "peran": "Sekretaris merangkap Anggota", "jabatan": "Penata Pertanahan Pertama"},
        {"nama": "KEPALA DESA", "nip": "", "peran": "Anggota", "jabatan": "Kepala Desa Modelomo"}])
    return {
        "nomor_risalah": "62 s.d. 65 / 2026", "hari_risalah": "Rabu",
        "tgl_risalah_terbilang": "dua", "bulan_risalah": "Desember",
        "tahun_risalah_terbilang": "dua ribu dua puluh enam",
        "tgl_risalah_pendek": "02/12/2026", "tgl_risalah": "02 Desember 2026",
        "nama_pertama": "Pemohon Contoh", "jumlah_bidang": 4,
        "nama_hak": "Hak Pakai", "nama_hak_rekomendasi": "Hak Pakai",
        "jenis_desa": "Desa", "nama_desa": "Modelomo", "kecamatan": "Kabila Bone",
        "panitia_nomor_sk": "202/SK-75.03.HP.01/XI/2026",
        "panitia_tanggal_sk": "27 November 2026",
        "panitia": panitia, "ttd": _tanda_tangan(panitia),
        "lindung_subjek": "bidang-bidang tanah tersebut",
        "lindung_kawasan": "Kawasan Perlindungan Setempat",
    }


# Konteks contoh dokumen kolektif, dipakai halaman Template
CONTOH = {sk_kolektif.JENIS: sk_kolektif.contoh, JENIS: contoh}


def lampiran(c):
    return lampiran_excel.buat(
        [("LAMPIRAN", "RISALAH PANITIA PEMERIKSAAN TANAH “A”"),
         ("NOMOR", c["nomor_risalah"]), ("TANGGAL", c["tgl_risalah"])], KOLOM, c["bidang"])


def rakit(k, ids, isian):
    """(ZIP berisi risalah DOCX dan lampiran XLSX dalam BytesIO, nama berkas unduhan)."""
    c = konteks_dari(k, ids, isian)
    risalah = io.BytesIO()
    docxgen.render(templat.jalur(JENIS), c, risalah)
    pokok = re.sub(r'[\\/:*?"<>|]', "-",
                   f"{c['nama_desa'] or 'tanpa desa'} - {c['jumlah_bidang']} bidang")
    return lampiran_excel.kemas([
        (f"Risalah kolektif - {pokok}.docx", risalah.getvalue()),
        (f"Lampiran risalah kolektif - {pokok}.xlsx", lampiran(c)),
    ]), f"Risalah kolektif - {pokok}.zip"
