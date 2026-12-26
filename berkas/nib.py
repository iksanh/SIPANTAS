# -*- coding: utf-8 -*-
"""NIB (nomor identifikasi bidang tanah): kode desa menurut BPN dan NIB dobel.

NIB 13 angka = kode wilayah BPN desanya (8 angka) + nomor urut bidang (5 angka),
ditulis 99.01.02.03.00571. Kode BPN bukan kode Kemendagri (ref_desa.kode).
NIB elektronik 14 angka tidak memuat kode desa, jadi hanya bisa sama persis.
"""
import re

PANJANG_KODE = 8
PANJANG_URUT = 5


def angka(teks):
    return re.sub(r"\D", "", teks or "")


def kode_rapi(teks):
    """"99.01.02.03" -> "99010203"; None bila bukan delapan angka."""
    rapat = re.sub(r"[\s.]", "", teks or "")
    return rapat if re.fullmatch(rf"[0-9]{{{PANJANG_KODE}}}", rapat) else None


def bertitik(kode):
    return ".".join(re.findall("..", kode or ""))


def kode_desa(k, desa_id):
    r = k.execute("SELECT kode_bpn FROM ref_desa WHERE id=?", (desa_id,)).fetchone()
    return (r[0] or "") if r else ""


def untuk_simpan(k, teks, desa_id):
    """Kode desa yang terisi otomatis tetapi belum diberi nomor = belum ada NIB."""
    if teks and desa_id and angka(teks) == kode_desa(k, desa_id):
        return None
    return teks


def _sama(a, desa_a, b, desa_b):
    if a == b and len(a) > PANJANG_URUT:
        return True
    if desa_a != desa_b or 14 in (len(a), len(b)):
        return False
    return a[-PANJANG_URUT:].zfill(PANJANG_URUT) == b[-PANJANG_URUT:].zfill(PANJANG_URUT)


def _pecah(teks, kode):
    """Angka NIB, dengan nomor urut setelah kode desa dilengkapi nolnya."""
    a = angka(teks)
    if kode and a.startswith(kode) and len(a) < PANJANG_KODE + PANJANG_URUT:
        urut = a[PANJANG_KODE:]
        return kode + urut.zfill(PANJANG_URUT) if urut else ""
    return a


def kembar(k, teks, desa_id, kecuali=None):
    """Berkas lain yang ber-NIB sama, termasuk milik petugas lain. Nomor urut hanya
    unik di dalam satu desa; NIB lengkap dibandingkan ke semua desa."""
    cari = _pecah(teks, kode_desa(k, desa_id))
    if not cari:
        return []
    baris = k.execute("""
        SELECT b.id, b.nomor_berkas, b.dibuat_oleh, t.nib, t.desa_id, d.nama AS desa,
               d.kode_bpn, c.nama AS kecamatan
        FROM bidang_tanah t JOIN berkas b ON b.id=t.berkas_id
        LEFT JOIN ref_desa d ON d.id=t.desa_id
        LEFT JOIN ref_kecamatan c ON c.id=d.kecamatan_id
        WHERE t.nib IS NOT NULL AND t.nib<>'' ORDER BY b.id""").fetchall()
    hasil = []
    for r in baris:
        lain = _pecah(r["nib"], r["kode_bpn"])
        if r["id"] != kecuali and lain and _sama(cari, desa_id, lain, r["desa_id"]):
            hasil.append(dict(r))
    return hasil


def daftar_kode(k):
    return [dict(r) for r in k.execute(
        "SELECT d.id, d.nama, d.jenis, d.kode_bpn, c.nama AS kecamatan FROM ref_desa d "
        "JOIN ref_kecamatan c ON c.id=d.kecamatan_id ORDER BY c.nama, d.nama")]


def usulan(k):
    """{desa_id: (kode, jumlah berkas)} untuk desa tanpa kode, dari NIB 13 angka yang
    sudah tercatat. Hanya bila semua NIB di desa itu sepakat dan kodenya tidak
    dipakai atau diusulkan untuk desa lain."""
    dipakai = {r[0] for r in k.execute("SELECT kode_bpn FROM ref_desa WHERE kode_bpn IS NOT NULL")}
    per_desa = {}
    for r in k.execute("SELECT t.desa_id, t.nib FROM bidang_tanah t JOIN ref_desa d "
                       "ON d.id=t.desa_id WHERE t.nib IS NOT NULL AND d.kode_bpn IS NULL"):
        a = angka(r["nib"])
        if len(a) == PANJANG_KODE + PANJANG_URUT:
            per_desa.setdefault(r["desa_id"], []).append(a[:PANJANG_KODE])
    calon = {i: (x[0], len(x)) for i, x in per_desa.items() if len(set(x)) == 1}
    semua = [kode for kode, _ in calon.values()]
    return {i: x for i, x in calon.items() if x[0] not in dipakai and semua.count(x[0]) == 1}


def simpan_kode(k, isian):
    """`isian`: {desa_id: teks}. Yang sah disimpan; kembalikan daftar masalahnya."""
    desa = {d["id"]: d for d in daftar_kode(k)}
    masalah, baru = [], {}
    for i, teks in isian.items():
        if i not in desa:
            continue
        kode = kode_rapi(teks) if teks.strip() else ""
        if kode is None:
            masalah.append(f"{desa[i]['nama']}: harus delapan angka")
        else:
            baru[i] = kode or None
    pemilik = {d["kode_bpn"]: i for i, d in desa.items() if d["kode_bpn"] and i not in baru}
    for i, kode in baru.items():
        if kode and kode in pemilik:
            masalah.append(f"{desa[i]['nama']}: kodenya sama dengan {desa[pemilik[kode]]['nama']}")
            continue
        if kode:
            pemilik[kode] = i
        k.execute("UPDATE ref_desa SET kode_bpn=? WHERE id=?", (kode, i))
    k.commit()
    return masalah
