

## 1. Paket Sistem

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git sqlite3 \
                    libreoffice-writer-nogui fonts-dejavu
sudo apt install -y ttf-mscorefonts-installer      # Times New Roman, Arial
```

Bookman Old Style tidak ada di paket Ubuntu. Salin dari komputer Windows kantor
(`C:\Windows\Fonts\BOOKOS*.TTF` — empat berkas). Jalankan dari PowerShell di komputer kantor:

```powershell
scp -i kunci.pem C:\Windows\Fonts\BOOKOS*.TTF ubuntu@<ip-server>:/tmp/
```

Lalu di server:

```bash
sudo mkdir -p /usr/share/fonts/truetype/bookman
sudo mv /tmp/BOOKOS*.TTF /usr/share/fonts/truetype/bookman/
sudo fc-cache -f
fc-list | grep -i bookman          # harus muncul
```

## 2. Kode dan Direktori Data

```bash
sudo mkdir -p /srv/sipantas /data/sipantas/{data,keluaran,pratinjau} /data/cadangan
sudo chown -R ubuntu:ubuntu /srv/sipantas /data/sipantas /data/cadangan

cd /srv/sipantas
git clone https://github.com/iksanh/SIPANTAS.git .
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

Repo ini privat? Pakai *deploy key* (SSH, read-only) di GitHub → Settings →
Deploy keys, lalu clone lewat `git@github.com:iksanh/SIPANTAS.git`.

Folder data dipindah ke `/data` lewat symlink, supaya tetap terpisah dari kode
seperti pada wakaf:

```bash
cd /srv/sipantas
ln -s /data/sipantas/data      data
ln -s /data/sipantas/keluaran  keluaran
ln -s /data/sipantas/pratinjau pratinjau
# symlink tidak cocok dengan pola "data/" di .gitignore; abaikan secara lokal
printf 'data\nkeluaran\npratinjau\n' >> .git/info/exclude
git status --short                 # harus kosong
```

## 3. Environment

```bash
sudo cp deploy/sipantas.env.contoh /etc/sipantas.env
python3 -c "import secrets; print(secrets.token_hex(32))"   # salin hasilnya
sudo nano /etc/sipantas.env          # tempel ke KUNCI_RAHASIA
sudo chown root:root /etc/sipantas.env
sudo chmod 600 /etc/sipantas.env
```

> `KUNCI_RAHASIA` jangan ditaruh di kode atau di repo. `HTTPS=1` membuat kuki
> sesi ber-tanda `Secure` — wajib, karena nginx melayani lewat HTTPS.

## 4. Data Awal

Ada dua pilihan.

**a. Memindahkan data dari komputer kantor** (yang selama ini menjalankan `jalankan.bat`):

1. Di komputer kantor, tutup jendela hitam SIPANTAS dulu, supaya basis datanya
   tidak sedang ditulisi.
2. Dari PowerShell, di folder `app\`:

   ```powershell
   scp -i kunci.pem data\berkas.db ubuntu@<ip-server>:/data/sipantas/data/
   scp -i kunci.pem -r data\foto  ubuntu@<ip-server>:/data/sipantas/data/
   ```

3. Kalau template pernah disunting lewat menu **Template** di komputer kantor,
   salin juga isinya (yang di git bisa jadi sudah ketinggalan):

   ```powershell
   scp -i kunci.pem templates\*.docx ubuntu@<ip-server>:/srv/sipantas/templates/
   ```

   Sesudahnya `git status` di server akan menandai template itu berubah.
   Sebaiknya di-commit dari komputer kantor supaya repo dan server sama
   (lihat bagian 9).

4. Periksa di server:

   ```bash
   sqlite3 /data/sipantas/data/berkas.db "PRAGMA integrity_check; SELECT COUNT(*) FROM berkas;"
   ```

**b. Mulai dari kosong.** Tidak perlu apa-apa: basis data, akun
`admin` / `admin123`, dan data referensi dibuat sendiri saat layanan pertama
kali menyala. Data lama dari Excel bisa diimpor sesudahnya:

```bash
cd /srv/sipantas
set -a && . /etc/sipantas.env && set +a
./venv/bin/python -m berkas.perkakas.impor_excel /path/ke/berkas.xlsx
```

## 5. systemd

```bash
ss -ltnp | grep -E ':800[0-9]'       # pastikan 8002 belum dipakai
sudo cp deploy/sipantas.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sipantas
sudo systemctl status sipantas
curl -sI http://127.0.0.1:8002/masuk | head -1     # HTTP/1.1 200 OK
```

Kalau porta 8002 sudah terpakai, ganti di `sipantas.service` **dan**
`nginx-sipantas.conf`.

Log aplikasi: `journalctl -u sipantas -f`.

## 6. nginx + TLS

```bash
sudo cp deploy/nginx-sipantas.conf /etc/nginx/sites-available/sipantas
sudo nano /etc/nginx/sites-available/sipantas     # ganti server_name
sudo ln -sf /etc/nginx/sites-available/sipantas /etc/nginx/sites-enabled/sipantas
sudo nginx -t && sudo systemctl reload nginx

sudo certbot --nginx -d sipantas.example.go.id
```

Subdomain baru perlu catatan DNS (A record ke IP server) sebelum certbot
dijalankan.

## 7. Akun

1. Buka `https://<domain>/masuk`, masuk sebagai `admin` / `admin123`.
2. **Segera ganti sandinya** di menu **Pengaturan → Pengguna**.
3. Buat satu akun per petugas. Jangan memakai akun bersama.
4. Periksa **Pengaturan → Kantor**: nama kantor dan kepala kantor.

## 8. Cadangan Harian

`deploy/backup.sh` mencadangkan tiga hal:
- `data/berkas.db`, disalin aman dengan `.backup` lalu diperiksa integritasnya;
- `data/foto/`;
- `templates/`.

`keluaran/` dan `pratinjau/` tidak ikut, karena keduanya dirakit ulang dari basis data.
Semuanya diunggah ke S3, dan salinan basis data serta template juga
disimpan 30 hari di `/data/cadangan`.

```bash
sudo apt install -y awscli
chmod +x /srv/sipantas/deploy/*.sh
sudo cp deploy/sipantas-backup.service deploy/sipantas-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sipantas-backup.timer
systemctl list-timers sipantas-backup
sudo systemctl start sipantas-backup && journalctl -u sipantas-backup -n 10   # uji sekali
```

Bucket-nya sama dengan wakaf (`cadangan-bpn-bonbol`), dengan prefix `sipantas/`.
Kredensial lewat IAM role instance atau `~ubuntu/.aws/credentials`, bukan di
dalam repo. Jadwalnya 02.30 WITA, setengah jam setelah wakaf.

Uji pemulihan minimal sekali:

```bash
gunzip -c /data/cadangan/sipantas-YYYYMMDD-HHMM.db.gz > /tmp/uji.db
sqlite3 /tmp/uji.db "PRAGMA integrity_check; SELECT COUNT(*) FROM berkas;"
```

Memulihkan sungguhan: `systemctl stop sipantas`, timpa
`/data/sipantas/data/berkas.db`, salin balik `foto/` dari S3
(`aws s3 sync s3://.../sipantas/foto /data/sipantas/data/foto`), lalu
`systemctl start sipantas`.

## 9. Pembaruan Versi

Kalau CI/CD (bagian 12) sudah dipasang, cukup `git push` ke `main`: GitHub
Actions menguji lalu menjalankan `perbarui.sh` sendiri. Cara manual di bawah
tetap berlaku, misalnya saat GitHub sedang bermasalah.

Dari komputer pengembang: commit lalu `git push`. Lalu di server:

```bash
/srv/sipantas/deploy/perbarui.sh
```

Skrip itu menjalankan lima langkah:
1. cadangan;
2. `git pull --ff-only`;
3. `pip install`;
4. `systemctl restart sipantas`;
5. menampilkan status layanan.

Restart wajib: `style.css` dan `app.js` diberi nomor versi saat aplikasi mulai,
dan perubahan skema basis data dijalankan `db.siapkan()` di saat yang sama.

**Kalau skripnya berhenti dengan pesan "template di server berbeda"**, artinya
ada petugas yang mengganti template lewat menu Template, sehingga `git pull`
bisa menimpanya. Pilih salah satu:

- **Simpan suntingan itu di repo** (dianjurkan):
  1. Unduh template dari server, dari menu Template atau lewat `scp`.
  2. Commit dan push dari komputer pengembang.
  3. Di server, jalankan `git checkout -- templates/`, lalu ulangi `perbarui.sh`.
- **Pertahankan yang di server untuk sementara:**
  `git stash && ./deploy/perbarui.sh && git stash pop`.

## 10. Pemeriksaan Setelah Deploy

- [ ] `systemctl status sipantas` aktif; `journalctl -u sipantas` bersih dari galat
- [ ] `https://…/masuk` tampil dengan judul SIPANTAS, bisa masuk, sandi admin sudah diganti
- [ ] Menu **Berkas** menampilkan data yang dipindah (jumlahnya sama dengan di komputer kantor)
- [ ] Buka satu berkas → tab **Cetak** → BAP, Risalah, dan SK terunduh sebagai DOCX
- [ ] Pratinjau PDF tampil, huruf Bookman benar, dan pergantian halaman sama dengan hasil Word
- [ ] Unggah satu foto lapangan; filenya muncul di `/data/sipantas/data/foto/`
- [ ] **Pengaturan → Penyimpanan** menampilkan ukuran folder tanpa galat
- [ ] Timer cadangan terdaftar, dan uji cadangan sekali menghasilkan `.gz` di S3

## 11. Yang Tidak Boleh Ada di Repo

- `KUNCI_RAHASIA`, sandi basis data, atau kredensial S3 → semuanya di `/etc/sipantas.env`.
- `data/` (basis data dan foto berisi nama, NIK, dan letak tanah pemohon),
  `backup/`, `keluaran/`, `pratinjau/`, dan `uji/emas/` → sudah ada di `.gitignore`.
- Repo GitHub sebaiknya **Private**.

## 12. CI/CD dengan GitHub Actions (OIDC AWS)

`.github/workflows/deploy.yml` berjalan di setiap push dan pull request:

1. **Uji** — `uji.uji_basis` dan `uji.uji_web`, sekali di SQLite dan sekali di
   PostgreSQL. Uji acuan (`uji_konteks`, `uji_dokumen`, `uji_hak_pakai`) tidak
   ikut karena butuh data pemohon sungguhan; tetap jalankan `uji.bat penuh`
   di komputer pengembang sebelum push.
2. **Pasang** — hanya untuk push ke `main` yang lolos uji. GitHub menukar token
   OIDC-nya dengan kredensial AWS sementara (tidak ada kunci AWS tersimpan di
   GitHub), lalu mengirim perintah lewat **SSM Run Command** ke instance:
   `perbarui.sh` sebagai `ubuntu`, kemudian memeriksa `http://127.0.0.1:8002/masuk`.
   Tidak perlu SSH dan porta 22 tidak perlu dibuka untuk GitHub.

Kalau `perbarui.sh` berhenti karena "template di server berbeda", job ini ikut
gagal dan pesannya tampil di log Actions. Bereskan seperti di bagian 9, lalu
klik **Re-run jobs**.

### Persiapan sekali saja

**a. Instance bisa dijangkau SSM.** AMI Ubuntu resmi sudah membawa SSM Agent.
Tambahkan policy `AmazonSSMManagedInstanceCore` ke IAM role instance (role yang
sama dengan yang dipakai `backup.sh` untuk S3). Periksa:

```bash
aws ssm describe-instance-information \
  --query "InstanceInformationList[].[InstanceId,PingStatus]" --output table   # Online
```

**b. OIDC provider GitHub** (sekali per akun AWS; lewati kalau sudah ada,
misalnya dari wakaf):

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

**c. IAM role untuk GitHub.** Isi `<ID_AKUN>`, `<REGION>`, dan `<ID_INSTANCE>`
di `deploy/aws/*.json` (salin dulu, jangan commit nilainya), lalu:

```bash
aws iam create-role --role-name sipantas-github-pasang \
  --assume-role-policy-document file://trust-policy.json
aws iam put-role-policy --role-name sipantas-github-pasang \
  --policy-name pasang-ssm --policy-document file://izin-pasang.json
```

Trust policy hanya menerima token dari repo `iksanh/SIPANTAS` **dan**
environment `produksi`; izinnya hanya `ssm:SendCommand` ke satu instance itu
dengan dokumen `AWS-RunShellScript`. Kalau nama repo berubah, ubah juga `sub`.

**d. GitHub** → Settings:

- **Environments** → buat `produksi`. Sebaiknya batasi ke cabang `main`
  (*Deployment branches*), dan tambahkan *Required reviewers* bila ingin
  setiap pemasangan disetujui dulu.
- **Secrets and variables → Actions → Variables** (bukan Secrets; tidak ada
  yang rahasia di sini):

  | Nama              | Contoh                                                  |
  |-------------------|---------------------------------------------------------|
  | `AWS_ROLE_ARN`    | `arn:aws:iam::123456789012:role/sipantas-github-pasang` |
  | `AWS_REGION`      | `ap-southeast-3`                                        |
  | `EC2_INSTANCE_ID` | `i-0abc123def4567890`                                   |

**e. Server** tetap memerlukan akses baca ke repo untuk `git pull` (deploy key
di bagian 2) dan `ubuntu` tetap boleh `sudo systemctl restart` tanpa sandi
(bawaan AMI Ubuntu).

Uji sekali dari tab **Actions** → **CI/CD** → **Run workflow** di `main`.

## 13. Foto ke Google Drive

Foto tetap masuk ke disk dulu, lalu `sipantas-drive.timer` mengunggahnya tiap 10
menit. File lokal tidak dihapus. Setelan `DRIVE_*` kosong berarti fitur ini mati.

1. Di laptop, dengan `client_secret.json` di `~/sipantas-rahasia/`:
   ```bash
   python -m berkas.perkakas.drive_masuk
   ```
2. Salin keempat baris `drive.env` ke `/etc/sipantas.env` lewat `sudo nano`.
   Jangan mengirimnya lewat chat atau menaruhnya di repo.
3. Di server:
   ```bash
   cd /srv/sipantas
   sudo systemd-run --pipe --wait --uid=ubuntu -p WorkingDirectory=/srv/sipantas \
     -p EnvironmentFile=/etc/sipantas.env venv/bin/python -m berkas.perkakas.drive_sinkron --dry-run
   sudo cp deploy/sipantas-drive.service deploy/sipantas-drive.timer /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl start sipantas-drive && journalctl -u sipantas-drive -n 20   # uji sekali
   sudo systemctl enable --now sipantas-drive.timer
   ```

Jangan menyinkronkan basis data laptop dan server ke akun yang sama: fotonya akan
tercampur di folder yang sama.

Untuk mencocokkan isi disk dengan Drive (hanya membaca, aman kapan saja):
```bash
sudo systemd-run --pipe --wait --uid=ubuntu -p WorkingDirectory=/srv/sipantas \
  -p EnvironmentFile=/etc/sipantas.env venv/bin/python -m berkas.perkakas.drive_periksa
```
Setiap foto dicek: file di server ada, sudah terunggah, ada di Drive dan bukan di
Sampah, MD5-nya sama, dan letaknya sesuai catatan. File di Drive atau di disk yang
tidak tercatat juga ditampilkan. Baris terakhir `SEMUA COCOK` berarti salinan di
Drive lengkap dan utuh. Bila timer sedang berjalan, ulangi sesudah timer selesai.

Foto yang file lokalnya tidak ada diambil dari Drive: di halaman berkas, galeri foto
HP, dan lampiran BAP. Bila Google terganggu, halaman menampilkan gambar pengganti dan
BAP tidak dibuat (petugas mendapat pesan). Uji nyata sesudah memperbarui server,
dengan satu foto yang dipindah sementara, **bukan dihapus**:
```bash
cd /srv/sipantas            # folder kode
sqlite3 data/berkas.db "SELECT id, berkas_id, nama_file FROM foto_lapang WHERE drive_status='migrated' LIMIT 1;"
sudo mv data/foto/NAMA_FILE /tmp/
# Buka /berkas/BERKAS_ID di web: fotonya harus tampil. Cetak BAP: fotonya harus ikut.
sudo mv /tmp/NAMA_FILE data/foto/
```

## 14. Koreksi Koorsub

Tombol **Siap koreksi** (tab Sidang & dokumen terbit) merakit BAP, Risalah, dan SK
tanpa nomor, lalu mengubahnya ke PDF dengan LibreOffice (paket
`libreoffice-writer-nogui` di bagian 1). Di laptop dengan Word, tiga dokumen
butuh sekitar 40 detik; batas `proxy_read_timeout 200s` di nginx cukup.

- PDF yang dibekukan dan PDF koreksi dari HP disimpan di `data/koreksi/`. Folder
  itu tidak bisa dirakit ulang, dan **belum ikut** `deploy/backup.sh`.
- Akun Koorsub dibuat di **Pengaturan → Pengguna** dengan peran **Koorsub**.
  Koorsub memeriksa lewat SIPANTAS Mobile; di web ia sama dengan petugas.

Cek setelah pembaruan:

```bash
# satu berkas contoh: tekan Siap koreksi di web, lalu
ls -l /srv/sipantas/SIPANTAS/data/koreksi/
```

## 15. Periksa Redaksi dengan AI

Tombol **Periksa redaksi (AI)** di tab Riwayat dan Dokumen mengirim teks yang sudah
disamarkan ke Claude Haiku (Anthropic). Bawaannya **mati**: tanpa `ANTHROPIC_API_KEY`
tombolnya tidak tampil dan tidak ada yang dikirim. «Rapikan spasi» selalu tersedia.

**Sebelum mengaktifkan di server**, pastikan kantor mengizinkan teks tersamar diproses
layanan di luar negeri. Penyamaran tidak menjamin 100%: nama yang tidak dikenal bisa
lolos bila petugas tidak menutupnya di pratinjau.

Mengaktifkan: buat kunci khusus server di Console Anthropic, pasang batas belanja
bulanan, isi `ANTHROPIC_API_KEY` di `/etc/sipantas.env`, lalu `systemctl restart sipantas`.
Mematikan: kosongkan barisnya dan restart; cabut kuncinya di Console bila bocor.

Pemakaian tercatat di `journalctl -u sipantas | grep redaksi-ai`: id petugas, jumlah
isian, jumlah token, dan jenis galat. Isi teks dan kunci tidak pernah dicatat.
