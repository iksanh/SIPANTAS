# -*- coding: utf-8 -*-
"""Keadaan turun lapang satu berkas: belum, siap, atau sudah.

    sudah   ada fotonya, dari unggahan web atau kiriman HP
    siap    bertanda berkas.tinjau_lapang dan belum ada fotonya; tampil di daftar
            Tinjau lapang SIPANTAS Mobile
    belum   selebihnya

Berkas yang sudah berfoto tidak bisa ditandai siap lagi. Tanda yang terlanjur
terpasang tidak dilepas begitu foto pertama masuk: tim bisa saja masih memotret,
dan daftar di HP bersumber dari tanda itu. Lepasnya lewat BAP atau Batalkan siap.
"""
BELUM, SIAP, SUDAH = "belum", "siap", "sudah"
KEADAAN = [(BELUM, "Belum turun lapang"), (SIAP, "Siap turun lapang"),
           (SUDAH, "Sudah turun lapang")]

# Foto HP yang sudah dipakai sebagai lampiran BAP punya salinan di foto_lapang,
# jadi hanya yang belum dipakai yang ditambahkan. `b` = tabel berkas.
SQL_JUMLAH_FOTO = ("((SELECT COUNT(*) FROM foto_lapang fl WHERE fl.berkas_id=b.id) + "
                   "(SELECT COUNT(*) FROM foto_hp fh WHERE fh.berkas_id=b.id "
                   "AND fh.dipakai_foto_id IS NULL))")


def jumlah_foto(k, berkas_id):
    r = k.execute(f"SELECT {SQL_JUMLAH_FOTO} FROM berkas b WHERE b.id=?", (berkas_id,)).fetchone()
    return r[0] if r else 0


def bertanda(k, berkas_id):
    r = k.execute("SELECT tinjau_lapang FROM berkas WHERE id=?", (berkas_id,)).fetchone()
    return bool(r and r[0])


def keadaan(tanda, n_foto):
    return SUDAH if n_foto else SIAP if tanda else BELUM


def pasang(k, berkas_id):
    """Pasang tanda siap. False bila berkasnya sudah berfoto (tandanya dibiarkan)."""
    if jumlah_foto(k, berkas_id):
        return False
    k.execute("UPDATE berkas SET tinjau_lapang=1 WHERE id=?", (berkas_id,))
    return True


def lepas(k, berkas_id):
    k.execute("UPDATE berkas SET tinjau_lapang=0 WHERE id=?", (berkas_id,))
