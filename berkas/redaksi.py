# -*- coding: utf-8 -*-
"""Perapian spasi dan tanda baca uraian riwayat dan dokumen pendukung.

Fungsi murni: tidak menyentuh basis data maupun jaringan. Ejaan, nama, dan
angka tidak diubah. Hasilnya dipratinjau dan diterapkan app.js (pasangRedaksi),
penyimpanannya lewat Simpan biasa.
"""
import re

BATAS_TEKS = 20000          # jumlah karakter semua isian dalam satu permintaan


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
