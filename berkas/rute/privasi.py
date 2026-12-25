# -*- coding: utf-8 -*-
"""Halaman kebijakan privasi, terbuka tanpa masuk.

Alamatnya didaftarkan di Google Cloud Console (Branding) sebagai syarat
menerbitkan aplikasi OAuth, jadi /privasi jangan diganti atau dikunci.
Email kontaknya diatur lewat setelan EMAIL_KONTAK.
"""
from flask import Blueprint, g

from .. import konfigurasi, web

bp = Blueprint("privasi", __name__)

EMAIL_BAWAAN = "iksanhariji@gmail.com"
DIPERBARUI = "26 Desember 2026"


def _isi(email):
    email = web.e(email)
    return f"""<div style="max-width:46rem;margin:2rem auto;padding:0 1rem">
<div class="kartu"><div class="badan" style="line-height:1.65">
<h1>Kebijakan Privasi SIPANTAS</h1>
<p>Terakhir diperbarui: {DIPERBARUI}</p>
<p>SIPANTAS (Sistem Panitia A Terpadu) adalah aplikasi kerja internal petugas
Kantor Pertanahan Kabupaten Bone Bolango untuk menyiapkan berkas pemeriksaan
tanah. Aplikasi ini hanya bisa dipakai petugas yang memiliki akun.</p>

<h2>Data yang disimpan</h2>
<ul>
<li>Data permohonan: nama, NIK, alamat, dan data lain para pihak, serta letak
dan keterangan bidang tanah.</li>
<li>Dokumen permohonan yang diunggah petugas dan teks hasil pembacaannya.</li>
<li>Foto lapangan, waktu pemotretan, dan koordinat lokasinya.</li>
<li>Akun petugas: nama, nama pengguna, dan kata sandi dalam bentuk hash.</li>
</ul>

<h2>Penggunaan data</h2>
<p>Data dipakai untuk memproses permohonan hak atas tanah dan menyusun dokumen
pemeriksaannya. Data tidak dijual dan tidak dipakai untuk iklan.</p>

<h2>Penggunaan Google Drive</h2>
<p>SIPANTAS dapat menyimpan foto lapangan dan cadangan basis data di akun Google
Drive yang ditetapkan pengelola. Izin yang diminta hanya <code>drive.file</code>,
sehingga aplikasi hanya dapat melihat, membuat, mengubah, dan menghapus file
yang dibuat atau dibuka dengan aplikasi ini, bukan file lain di Drive tersebut.
Data dari Google tidak dipakai untuk iklan atau melatih model kecerdasan buatan.</p>
<p>Penggunaan informasi yang diterima dari Google API mematuhi
<a href="https://developers.google.com/terms/api-services-user-data-policy">Google
API Services User Data Policy</a>, termasuk ketentuan Limited Use.</p>
<p>Izin ini dapat dicabut kapan saja oleh pemilik akun Google di
<a href="https://myaccount.google.com/permissions">halaman izin akun Google</a>.</p>

<h2>Pemeriksaan ejaan dengan kecerdasan buatan</h2>
<p>Bila diaktifkan pengelola, petugas dapat memeriksa ejaan uraian riwayat tanah
dan dokumen pendukung dengan layanan kecerdasan buatan Claude dari Anthropic,
yang diproses di luar server SIPANTAS. Sebelum dikirim, nama, tanggal, dan nomor
yang dikenali disamarkan dengan kode, dan petugas melihat dulu teks yang akan
dikirim. Penyamaran otomatis dapat melewatkan sebagian data, sehingga petugas
wajib memeriksanya. Usulannya hanya dipakai bila disetujui petugas.</p>

<h2>Penyimpanan dan akses</h2>
<p>Data disimpan di server SIPANTAS dan di layanan penyimpanan awan yang dipakai
untuk cadangan. Akses lewat aplikasi dibatasi menurut akun dan wewenang petugas.</p>

<h2>Kontak</h2>
<p>Pertanyaan, atau permintaan untuk memperbaiki maupun menghapus data, dapat
dikirim ke <a href="mailto:{email}">{email}</a>.</p>

<p><a href="/">Kembali ke SIPANTAS</a></p>
</div></div></div>"""


@bp.get("/privasi")
def halaman():
    email = konfigurasi.ambil("EMAIL_KONTAK").strip() or EMAIL_BAWAAN
    return web.layout("Kebijakan Privasi", _isi(email), g.pengguna)
