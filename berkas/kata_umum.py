# -*- coding: utf-8 -*-
"""Kata yang boleh terkirim ke AI apa adanya (samaran.py).

Disusun tangan dari istilah surat dan pertanahan. Kata yang juga lazim menjadi
nama orang sengaja TIDAK dimasukkan: lebih baik tersamar dan dibuka petugas
daripada nama pemohon terkirim. Semuanya huruf kecil.
"""
from .aiw import BULAN

BILANGAN = """nol satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas belas puluh
seratus ratus seribu ribu juta koma meter persegi""".split()

_KATA = """
a.n an a.n. s.d d.a u.p tsb dgn yg utk dll dst dsb sdr sdri alm almh tgl no nomor

ada adalah adapun agar akan akhir akhirnya antara antaranya apabila atas atau awal awalnya bagi
bahwa bahkan baik bagian banyak baru bawah beberapa belum berada berdasarkan berikut berikutnya
beserta besar biasa bila boleh bukan bukti cara cukup dalam dan dapat dari daripada dekat demikian
dengan depan di dia dilakukan dimaksud diri dulu dahulu guna hal hanya harus hasil hingga ia ialah
ini isi isinya itu jadi jika juga jumlah kali karena ke kecil kecuali kemudian kembali kepada
ketika kini kurang lagi lain lainnya lalu lama lebih lengkap lewat luar maka mana masa masih
masing masing-masing maupun melalui memiliki mempunyai mengenai menjadi menurut mereka merupakan
milik miliknya mulai nama namun oleh pada para paling per pernah pertama kedua ketiga keempat
kelima pula saat saja salah sama sampai samping sangat satu-satunya sebagai sebagaimana sebagian
sebelah sebelum sebelumnya sebesar sebuah secara sedang sedangkan sehingga sejak sejumlah sekarang
sekaligus sekitar selaku selain selama selanjutnya seluas seluruh seluruhnya semua semula
sendiri seorang seperti serta sesuai sesudah setelah setempat setiap siapa sisa suatu sudah supaya
tanpa telah tempat tentang terakhir terdahulu terdapat terdiri terhadap terjadi terletak termasuk
tersebut terus terus-menerus menerus tetap tetapi tiap tidak turun temurun turun-temurun umum
untuk walaupun yaitu yakni yang bersama bersama-sama lisan tertulis tulisan tangan benar sah resmi

tanah bidang bidangnya lahan kavling kapling persil petak objek obyek subjek luas luasnya letak
batas batasnya berbatasan berbatas utara timur selatan barat laut tenggara daya jalan lorong gang
sungai kali saluran selokan parit pantai danau hutan kebun ladang sawah tegalan pekarangan
perumahan rumah tinggal bangunan gedung toko ruko kios gudang masjid mushola musholla mesjid
sekolah madrasah pesantren kuburan pemakaman lapangan pagar tembok patok tanda kosong kering basah
darat permanen semi atasnya desa kelurahan kecamatan kabupaten kota provinsi propinsi dusun
lingkungan kampung negara negeri adat ulayat blok peta gambar ukur pengukuran terpisah

hak haknya guna usaha pakai pengelolaan wakaf sertipikat sertifikat buku surat ukuran sementara
eigendom warkah pemegang pemilik pemiliknya kepemilikan penguasaan penguasa pemilikan
penggunaan pemanfaatan peruntukan perolehan peralihan pelepasan pemisahan pemecahan penggabungan
pembagian pembaruan perpanjangan peningkatan pemberian pendaftaran permohonan pemohon termohon
kuasa penerima pemberi penjual pembeli pewaris waris warisan ahli hibah wasiat tukar menukar lelang
jual beli sewa gadai pinjam ganti rugi harga uang tunai lunas pelunasan pembayaran bayar pembelian
penjualan penyerahan pengalihan sengketa perkara jaminan agunan utang keberatan pihak

dikuasai menguasai dikuasainya dimiliki dijual menjual dijualnya terjual dibeli membeli dibelinya
diperoleh memperoleh diperolehnya diwariskan mewariskan diwarisi mewarisi dihibahkan menghibahkan
diwakafkan mewakafkan ditukar menukar ditukarkan dialihkan beralih diserahkan menyerahkan
diberikan memberikan dibagi dibagikan membagi dilepaskan melepaskan digarap menggarap penggarap
garapan dibuka membuka diolah mengolah ditanami dipergunakan digunakan dimanfaatkan menggunakan
dibangun membangun ditempati menempati dihuni dipinjam disewa disewakan digadaikan diganti
dibayar membayar dilunasi dibuat membuat dibuatkan diterbitkan menerbitkan terbit dikeluarkan
ditandatangani menandatangani diketahui mengetahui dikuatkan disahkan dilegalisir dilegalisasi
disaksikan menyatakan dinyatakan menerangkan diterangkan dimohon dimohonkan memohon mengajukan
diajukan tercatat dicatat terdaftar didaftarkan tertulis tercantum meninggal dunia wafat
berasal asal bertempat berupa berlaku dilampirkan terlampir disebut menikah

surat akta akte kwitansi kuitansi keterangan pernyataan perjanjian kesepakatan persetujuan
keputusan penetapan pengesahan pengakuan pengantar permintaan rekomendasi izin ijin berita acara
risalah daftar formulir dokumen berkas lampiran salinan fotokopi fotocopy foto copy kopi asli
legalisir kartu tanda penduduk keluarga kelahiran kematian nikah pajak bumi setoran bukti
pelunasan bea balik ikrar penguasaan fisik yuridis data identitas tertanggal bermaterai materai
meterai segel dibawah tangan hadapan dihadapan ktp kk nik nib npwp pbb sppt stts sspd bphtb ajb
aiw apaiw shm hgb hgu sk skt skpt sppf spptg pbt ppat ppats ppaiw kua rt rw bpn atr un nop

kepala camat lurah bupati walikota gubernur menteri notaris pejabat pembuat sementara pegawai
pencatat sekretaris ketua anggota pengurus nazhir nadzir wakif saksi saksi-saksi panitia petugas
kantor badan dinas instansi pemerintah pemerintahan daerah republik indonesia pertanahan nasional
agraria tata ruang agama urusan pengadilan yayasan perseroan terbatas pt cv koperasi lembaga
masyarakat warga selaku jabatan pekerjaan alamat tahun bulan hari tanggal

orang tua orangtua ayah ibu bapak anak anaknya anak-anak anak-anaknya kandung kandungnya suami
istri isteri istrinya suaminya saudara saudaranya kakak adik kakek nenek cucu paman bibi keponakan
keturunan almarhum almarhumah janda duda sepupu mertua menantu

m m² ha hektar are rp rupiah lembar rangkap buah lihat tertera
"""

KATA_UMUM = frozenset(_KATA.split()) | frozenset(BILANGAN) | frozenset(BULAN)
