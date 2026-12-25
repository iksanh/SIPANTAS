# -*- coding: utf-8 -*-
"""Mengganti data pemohon dengan kode sebelum teksnya dikirim ke AI.

    "dibeli Budi Santoso, AJB No. 12/2005"  ->  "dibeli [NAMA_1], AJB No. [ANGKA_1]"

Fungsi murni: tidak menyimpan, mencatat, atau mengirim apa pun. Pasangan kode
dan data aslinya hanya dikembalikan ke pemanggil dan tidak boleh ikut dikirim.

Terkunci (tidak bisa dibuka petugas): nama dari formulir dan referensi,
tanggal, dan semua yang memuat angka. Kata berhuruf besar yang tidak dikenal
disamarkan tetapi boleh dibuka, karena bisa saja typo. Kata berhuruf kecil yang
tidak dikenal hanya ditandai: nama yang lolos di sini ditutup petugas.
"""
import hashlib
import json
import re
import unicodedata

from .aiw import BULAN
from .kata_umum import BILANGAN, KATA_UMUM

MIN_HURUF = 3               # potongan nama lebih pendek dari ini tidak dikunci

KODE = r"\[(?:NAMA|TANGGAL|ANGKA)_\d+\]"
_BULAN = "|".join(BULAN)
_BIL = "|".join(BILANGAN)
_SEBUT = "|".join(b for b in BILANGAN if b not in ("koma", "meter", "persegi"))
# "3 Mei 2005", "3-Mei-2005", "03/05/2005", "Mei 2005", "tiga bulan Mei"
_TANGGAL = (rf"\b\d{{1,2}}\s*[-/.]\s*\d{{1,2}}\s*[-/.]\s*\d{{2,4}}\b"
            rf"|\b\d{{1,2}}\s*[-/.]?\s*(?:{_BULAN})\b(?:\s*[-/.]?\s*\d{{2,4}}\b)?"
            rf"|\b(?:{_BULAN})\s+\d{{4}}\b"
            rf"|\b(?:{_SEBUT})(?:\s+(?:{_SEBUT}))*\s+(?:bulan\s+)?(?:{_BULAN})\b(?:\s+\d{{4}}\b)?")
# satu kata yang memuat angka, berikut satuan dan terbilangnya bila ada; atau
# dua bilangan berhuruf atau lebih ("dua ribu lima"). Awal katanya hanya dicoba
# di batas kata, supaya teks panjang tanpa angka tidak dibaca berulang-ulang.
_ANGKA = (r"(?:(?<![^\s()\[\],;:])[^\s()\[\],;:\d]*)?\d(?:[^\s()\[\];:]*[^\s()\[\];:.,])?"
          rf"(?:(?:\s*m[²2]?)?\s*\((?:\s*(?:{_BIL}))+\s*\))?"
          rf"|\b(?:{_SEBUT})(?:\s+(?:koma\s+)?(?:{_SEBUT}))+\b")
_KATA = r"[^\W\d_]+(?:['’.\-][^\W\d_]+)*"

# Kata umum yang juga dipakai sebagai nama orang: ditandai, bukan dilewatkan.
RAGU = frozenset(BULAN) | {"cucu"}
# Pelengkap alamat yang tidak ikut menentukan nama tempatnya.
_PELENGKAP = {"rt", "rw", "no", "nomor", "blok"}

_LAIN = re.compile(f"(?P<mirip>{KODE})|(?P<tanggal>{_TANGGAL})|(?P<angka>{_ANGKA})"
                   f"|(?P<kata>{_KATA})", re.I)


def _potongan(kata):
    """Kata utuh dan pecahannya, huruf kecil: "an.Budi" -> {an.budi, an, budi}."""
    kata = kata.lower()
    return {kata, *re.split(r"['’.\-]", kata)}


def _umum(kata):
    kata = kata.lower()
    return kata in KATA_UMUM or all(p in KATA_UMUM for p in re.split(r"['’.\-]", kata))


def _frasa_umum(lain):
    """Alamat yang seluruhnya kata umum ("Kampung Baru") hanya bisa dikenali
    sebagai frasa; satu kata saja ("Jalan") terlalu umum untuk disamarkan."""
    for potong in re.split(r"[,;\n\d/]+", " \n".join(lain)):
        kata = re.findall(_KATA, potong)
        while kata and kata[0].lower() in _PELENGKAP:
            kata.pop(0)
        while kata and kata[-1].lower() in _PELENGKAP:
            kata.pop()
        if len(kata) > 1 and all(map(_umum, kata)):
            yield " ".join(kata)


def _pola_frasa(frasa):
    """Dicari lebih dulu dan terpisah, supaya "an.Budi Santoso" tetap dikenali
    walau menempel ke kata sebelumnya."""
    frasa = {tuple(re.split(r"[\s.\-/]+", n.strip(" .-/\n\t"))) for n in frasa
             if len(n.strip()) >= MIN_HURUF}
    frasa.discard(("",))
    if not frasa:
        return None
    pilihan = "|".join(r"[\s.\-/]+".join(map(re.escape, f))
                       for f in sorted(frasa, key=lambda f: (-len(" ".join(f)), f)))
    return re.compile(rf"(?<!\w)(?:{pilihan})(?!\w)", re.I)


def _temuan(teks, frasa):
    """(jenis, awal, akhir) berurutan: frasa dulu, sisanya pola lain."""
    awal = 0
    batas = [m.span() for m in frasa.finditer(teks)] if frasa else []
    for a, b in batas + [(len(teks), None)]:
        for m in _LAIN.finditer(teks[awal:a]):
            yield m.lastgroup, awal + m.start(), awal + m.end()
        if b is not None:
            yield "nama", a, b
            awal = b


def buang_tak_terlihat(teks):
    """Karakter tak kasatmata (mis. zero-width space) bisa membelah nama."""
    return "".join(c for c in teks if unicodedata.category(c) != "Cf")


_JENIS = {"nama": "NAMA", "tanggal": "TANGGAL", "angka": "ANGKA", "mirip": "ANGKA"}


def samarkan(isian, nama=(), lain=(), buka=(), tutup=()):
    """Daftar teks -> (daftar bagian per teks, {kode: teks asli}).

    nama         nama orang/badan/tempat: disamarkan utuh maupun per kata
    lain         alamat dan batas: kata khususnya, dan frasa yang seluruhnya kata umum
    buka, tutup  pilihan petugas; `buka` tidak berlaku untuk yang terkunci
    """
    terkunci = {p for v in (*nama, *lain) for k in re.findall(_KATA, v)
                for p in _potongan(k) if len(p) >= MIN_HURUF and not _umum(p)}
    terkunci |= RAGU & {p for v in nama for k in re.findall(_KATA, v) for p in _potongan(k)}
    buka = {b.lower() for b in buka}
    tutup = {t.lower() for t in tutup}
    frasa = _pola_frasa([*nama, *_frasa_umum(lain)])
    peta, kode_dari, jumlah = {}, {}, {}

    def kode(jenis, asli, kunci):
        if (jenis, asli) not in kode_dari:
            jumlah[jenis] = jumlah.get(jenis, 0) + 1
            baru = f"[{jenis}_{jumlah[jenis]}]"
            kode_dari[jenis, asli], peta[baru] = baru, asli
        return {"kode": kode_dari[jenis, asli], "asli": asli, "kunci": kunci}

    def satu(teks):
        bagian, akhir = [], 0

        def biasa(potong):
            if not potong:
                return
            if bagian and set(bagian[-1]) == {"teks"}:
                bagian[-1]["teks"] += potong
            else:
                bagian.append({"teks": potong})

        for jenis, a, b in _temuan(teks, frasa):
            biasa(teks[akhir:a])
            akhir, asli = b, teks[a:b]
            if jenis != "kata":
                bagian.append(kode(_JENIS[jenis], asli, True))
                continue
            potongan = _potongan(asli)
            if potongan & terkunci:
                bagian.append(kode("NAMA", asli, True))
            elif asli.lower() in tutup or (potongan & tutup and asli.lower() not in buka):
                bagian.append(kode("NAMA", asli, False))
            elif potongan & RAGU and not re.search(r"\bbulan\s+$", teks[max(0, a - 12):a], re.I):
                bagian.append({"teks": asli, "asing": True})
            elif _umum(asli):
                biasa(asli)
            elif asli != asli.lower() and asli.lower() not in buka:
                bagian.append(kode("NAMA", asli, False))
            else:
                bagian.append({"teks": asli, "asing": True})
        biasa(teks[akhir:])
        return bagian

    return [satu(t) for t in isian], peta


def gabung(bagian):
    """Teks yang dikirim: kode di tempat data aslinya."""
    return "".join(b.get("kode") or b["teks"] for b in bagian)


def kembalikan(teks, peta):
    """Kode -> data asli. Kode yang tidak dikenal dibiarkan."""
    return re.sub(KODE, lambda m: peta.get(m.group(0), m.group(0)), teks)


def tanda(daftar_teks):
    """Sidik jari teks tersamar: yang dikirim harus sama dengan yang dilihat petugas."""
    return hashlib.sha256(json.dumps(daftar_teks).encode("ascii")).hexdigest()
