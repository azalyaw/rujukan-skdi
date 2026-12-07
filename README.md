# Rujukan SKDI

Situs statis untuk daftar penyakit SKDI 2012, SNPPDI 2019, dan SKDI 2026. Tidak ada server, database, atau biaya bulanan. Satu-satunya biaya adalah nama domain.

Setiap penyakit adalah satu file teks di folder `penyakit/`. Mesin `build.py` mengubah semua file itu menjadi situs lengkap dengan pencarian, filter level, mode gelap, dan tampilan ponsel.

## Isi folder

```
penyakit/       satu file .md per penyakit (di sinilah Anda menulis)
halaman/        halaman biasa, misalnya tentang.md
static/         gaya.css, app.js, favicon (tampilan)
situs.yml       nama situs, domain, nama Anda
TEMPLATE.md     kerangka untuk penyakit baru
build.py        mesin pembuat situs
```

## Menambah penyakit

1. Salin `TEMPLATE.md`, simpan di folder `penyakit/` dengan nama alamat web, misalnya `gagal-jantung-kronik.md`. Pakai huruf kecil dan tanda hubung.
2. Isi blok data di atas (judul, ICD-10, sistem, level di tiga versi, referensi), lalu tulis isinya.
3. Ubah `status: draf` menjadi `status: terbit` bila siap tampil.

Halaman berstatus `draf` tidak ikut diterbitkan, jadi Anda bisa menulis sedikit demi sedikit. Tiga halaman bawaan berstatus `contoh` dan menampilkan label kuning. Hapus ketiganya (atau ganti isinya dan ubah statusnya) sebelum situs dipublikasikan, karena level dan isinya hanya ilustrasi.

Penulisan isi memakai Markdown: `## Judul bagian`, `- butir`, `**tebal**`, dan tabel dengan `|`. Tiga jenis kotak khusus tersedia:

```
!!! bahaya "Tanda bahaya"
    Isi kotak merah.

!!! rujuk "Kriteria rujukan"
    Isi kotak biru.

!!! catatan "Catatan"
    Isi kotak abu-abu.
```

Isi kotak harus menjorok empat spasi.

## Mencoba di komputer (opsional)

Butuh Python 3.9 atau lebih baru.

```
pip install -r requirements.txt
python build.py
python -m http.server -d dist 8000
```

Buka `http://localhost:8000`. Build akan memberi peringatan bila ada isian yang kosong atau level yang salah ketik.

## Menerbitkan gratis dengan GitHub Pages

Cara ini tidak memerlukan Python di komputer Anda. Anda bisa menulis langsung di situs GitHub (tombol Add file, lalu Create new file), dan situs diperbarui otomatis setiap kali Anda menyimpan.

1. Buat akun di github.com dan repositori baru yang bersifat **Public**. GitHub Pages gratis untuk repositori publik.
2. Unggah seluruh isi folder ini ke repositori, termasuk folder tersembunyi `.github`.
3. Buka Settings, lalu Pages. Pada Source pilih **GitHub Actions**.
4. Tunggu proses di tab Actions selesai (sekitar satu menit). Situs tampil di `namauser.github.io/nama-repo`.
5. Pada tahap ini isi `base_path: /nama-repo` di `situs.yml` supaya tautan dan tampilan benar.

## Memasang domain .com sendiri

1. Beli domain di registrar yang tidak menaikkan harga perpanjangan, misalnya Cloudflare Registrar, Porkbun, atau Namecheap. Perkiraan US$10 sampai 12 per tahun. Waspadai promo tahun pertama yang harga perpanjangannya jauh lebih mahal.
2. Di `situs.yml`, isi `domain: namadomain.com` dan kosongkan lagi `base_path`.
3. Di pengaturan DNS registrar, tambahkan empat catatan **A** untuk `@` (domain utama) yang menunjuk ke `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`. Tambahkan satu catatan **CNAME** untuk `www` yang menunjuk ke `namauser.github.io`. Bila angka ini berubah, GitHub mencatatnya di dokumentasi Pages.
4. Di GitHub, Settings, Pages, isi kolom Custom domain dengan domain Anda dan centang Enforce HTTPS setelah tersedia. Propagasi DNS bisa memakan waktu beberapa menit sampai beberapa jam.

## Catatan isi

- Ringkas pedoman dengan kata sendiri dan tautkan ke dokumen aslinya. Menyalin teks atau tabel pedoman bisa melanggar hak cipta penerbitnya.
- Tulis nama sistem organ persis sama di semua halaman agar filter berfungsi.
- Kolom `diperbarui` tampil sebagai tanggal peninjauan. Perbarui setiap kali Anda memeriksa ulang halaman.
- Jika font tidak ingin dimuat dari Google Fonts, baris `<link>` di `build.py` bisa diganti dengan font yang disimpan sendiri.
