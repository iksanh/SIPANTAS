# -*- coding: utf-8 -*-
"""Lampiran dokumen kolektif (Risalah dan SK) sebagai berkas Excel.

Dipakai risalah_kolektif.py dan sk_kolektif.py; susunan kolomnya milik
masing-masing karena nomor kolomnya dirujuk naskah dokumennya.
"""
import io
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties


def buat(kepala, kolom, bidang):
    """Lampiran sebagai XLSX (bytes), siap cetak F4 mendatar.

    kepala = [(label, isi), ...] di atas tabel
    kolom  = [(judul, kunci, lebar), ...]; kunci None = nomor urut baris
    bidang = [dict, ...] satu baris tabel per bidang
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Lampiran"
    huruf = "Bookman Old Style"
    for i, (label, isi) in enumerate(kepala, 1):
        for letak, teks in ((1, label), (3, f": {isi}")):
            ws.cell(i, letak, teks).font = Font(name=huruf, size=12, bold=True)

    garis = Border(*[Side(style="thin")] * 4)
    JUDUL = len(kepala) + 2
    NOMOR = JUDUL + 1
    for j, (judul, _, lebar) in enumerate(kolom, 1):
        ws.column_dimensions[get_column_letter(j)].width = lebar
        for baris, isi, tebal in ((JUDUL, judul, True), (NOMOR, j, False)):
            s = ws.cell(baris, j, isi)
            s.font = Font(name=huruf, size=9, bold=tebal)
            s.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            s.border = garis
    for i, b in enumerate(bidang, 1):
        for j, (_, kunci, _) in enumerate(kolom, 1):
            nilai = b[kunci] if kunci else i
            s = ws.cell(NOMOR + i, j)
            if isinstance(nilai, str):
                # teks apa adanya: NIK/NIB tidak dibulatkan, "=..." bukan rumus
                s.value = nilai or None
                if nilai:
                    s.data_type = "s"
                s.number_format = "@"
            else:
                s.value = nilai
                s.number_format = "#,##0"
            s.font = Font(name=huruf, size=9)
            s.alignment = Alignment(horizontal="left" if isinstance(nilai, str) else "center",
                                    vertical="top", wrap_text=True)
            s.border = garis
        # Excel tidak menghitung sendiri tinggi baris buatan program
        ws.row_dimensions[NOMOR + i].height = 13 * max(
            sum(-(-len(x) * 1.25 // lebar) or 1 for x in str(b[kunci]).split("\n"))
            for _, kunci, lebar in kolom if kunci) + 4
    ws.row_dimensions[JUDUL].height = 52

    ws.freeze_panes = ws.cell(NOMOR + 1, 3)
    ws.print_title_rows = f"{JUDUL}:{NOMOR}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 14                    # Folio 8,5 x 13 inci (F4)
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    keluar = io.BytesIO()
    wb.save(keluar)
    return keluar.getvalue()


def kemas(berkas):
    """[(nama, bytes), ...] -> ZIP dalam BytesIO."""
    keluar = io.BytesIO()
    with zipfile.ZipFile(keluar, "w", zipfile.ZIP_DEFLATED) as z:
        for nama, isi in berkas:
            z.writestr(nama, isi)
    keluar.seek(0)
    return keluar
