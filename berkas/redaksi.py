# -*- coding: utf-8 -*-
"""Perapian spasi dan tanda baca uraian riwayat dan dokumen pendukung.

Fungsi murni: tidak menyentuh basis data maupun jaringan. Ejaan, nama, dan
angka tidak diubah. Hasilnya dipratinjau dan diterapkan app.js (pasangRedaksi),
penyimpanannya lewat Simpan biasa.
"""
import difflib
import re

from . import konfigurasi, samaran
from .kata_umum import BILANGAN, KATA_UMUM

BATAS_TEKS = 20000          # jumlah karakter semua isian dalam satu permintaan


def ai_siap():
    """Kunci AI terisi. Yang dipakai hanya ada-tidaknya; isinya jangan sampai ke peramban."""
    return bool(konfigurasi.ambil("ANTHROPIC_API_KEY").strip())


def _sela(m):
    """Satu spasi sesudah koma/titik koma yang menempel ke kata berikutnya."""
    kata = m.group(0)
    if re.search(r"\d", kata):          # nomor surat dan luas tidak disentuh
        return kata
    return re.sub(r"([,;])(?=[^\W\d_])", r"\1 ", kata)


def rapikan(teks):
    """Rapikan spasi per baris; ganti barisnya tetap. Diulang hasilnya sama."""
    hasil = []
    for baris in re.sub(r"\r\n?", "\n", teks or "").split("\n"):
        baris = re.sub(r"\s+", " ", baris).strip()
        baris = re.sub(r"\S+", _sela, baris)
        baris = re.sub(r"\( +", "(", baris)
        baris = re.sub(r" +(?=\)|[,;:](?:\W|$))", "", baris)
        # titik-titik isian ("oleh ......" atau ". . . .") bukan titik kalimat
        baris = re.sub(r"(?<![. ]) +(?=\.(?! *\.)(?:[\s);,]|$))", "", baris)
        hasil.append(baris)
    return "\n".join(hasil)


# Singkatan yang boleh dipanjangkan AI tanpa dianggap mengubah makna.
_PANJANG = {
    "blm": "belum", "dgn": "dengan", "dlm": "dalam", "dr": "dari", "kpd": "kepada",
    "krn": "karena", "pd": "pada", "sdh": "sudah", "sblm": "sebelum", "tdk": "tidak",
    "tgl": "tanggal", "thn": "tahun", "tsb": "tersebut", "ttg": "tentang",
    "utk": "untuk", "yg": "yang",
}
_KATA_DIKENAL = KATA_UMUM | frozenset(BILANGAN)
MIRIP_MIN = 0.7             # typo -> kata yang dikenal
MIRIP_ASING = 0.9           # typo -> kata yang tidak ada di daftar
_UNSUR = re.compile(samaran.KODE + r"|[^\W\d_]+")


def _unsur(teks):
    """Kata (huruf kecil, singkatan dipanjangkan) dan kode, menurut urutannya."""
    kecil = (m.group().lower() for m in _UNSUR.finditer(teks))
    return [_PANJANG.get(k, k) for k in kecil]


def _hanya_ejaan(lama, baru, kapital):
    """Kata `lama` yang tidak dikenal dibetulkan menjadi kata yang mirip. Kata asing
    berhuruf besar (`kapital`) mungkin nama, jadi tidak dianggap ejaan."""
    if lama == baru:
        return True
    if lama in _KATA_DIKENAL or lama.startswith("di") != baru.startswith("di"):
        return False
    if baru not in _KATA_DIKENAL and baru in kapital:
        return False
    batas = MIRIP_MIN if baru in _KATA_DIKENAL else MIRIP_ASING
    return difflib.SequenceMatcher(None, lama, baru).ratio() >= batas


def periksa_jawaban(asal, jawaban):
    """Nilai jawaban AI terhadap teks asalnya; keduanya masih tersamar.

    "tolak"  kode hilang, bertambah, atau tertukar urutannya; ada angka baru; kosong
    "besar"  ada kata yang ditambah, dihapus, atau diganti, atau baris yang digabung:
             maknanya mungkin berubah, petugas harus memeriksa dan mencentang sendiri
    "baik"   hanya ejaan, pemisahan kata, singkatan lazim, dan tanda baca
    """
    if not jawaban.strip():
        return "tolak"
    if re.findall(samaran.KODE, asal) != re.findall(samaran.KODE, jawaban):
        return "tolak"
    if re.search(r"\d", re.sub(samaran.KODE, "", jawaban)):
        return "tolak"

    if asal.count("\n") != jawaban.count("\n"):
        return "besar"
    lama, baru = _unsur(asal), _unsur(jawaban)
    kapital = {k.lower() for k in _UNSUR.findall(jawaban) if k != k.lower()}
    # autojunk bawaan: teks panjang berulang tetap cepat; paling buruk jadi "besar"
    beda = difflib.SequenceMatcher(None, lama, baru).get_opcodes()
    for jenis, a, b, c, d in beda:
        x, y = lama[a:b], baru[c:d]
        if jenis == "equal" or "".join(x) == "".join(y):      # "di beli" -> "dibeli"
            continue
        if len(x) != len(y) or not all(_hanya_ejaan(p, q, kapital) for p, q in zip(x, y)):
            return "besar"
    return "baik"
