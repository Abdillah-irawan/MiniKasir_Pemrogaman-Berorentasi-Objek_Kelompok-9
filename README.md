# MiniKasir — Point of Sales Toko Retail

Aplikasi kasir berbasis web untuk proyek UAS Pemrograman Berorientasi Objek. Dibangun menggunakan **Python + Flask**, **HTML/CSS/JavaScript**, dan **SQLite**. Data disimpan permanen di `instance/minikasir.sqlite3`.

## Fitur yang tersedia

- Dashboard: omzet dan jumlah transaksi hari ini, jumlah produk, peringatan stok rendah, grafik 7 hari, serta transaksi terbaru.
- Data produk: tambah, edit, hapus, pencarian, filter kategori, barcode, satuan PCS/KG/LUSIN, stok, dan foto produk (termasuk input kamera di perangkat yang mendukung).
- Kasir/POS: katalog produk, pencarian nama/barcode, filter kategori, keranjang, ubah jumlah, validasi stok, pembayaran tunai, dan kembalian.
- Barcode: mendukung scanner USB (scanner bertindak seperti keyboard). Pemindaian kamera tersedia pada browser yang mendukung `BarcodeDetector` dan izin kamera.
- Transaksi: penyimpanan transaksi dan detail, pengurangan stok secara atomik, nomor transaksi unik, serta validasi ulang di backend.
- Struk: detail transaksi dan cetak melalui browser / simpan sebagai PDF.
- Riwayat transaksi: pencarian kode dan filter tanggal.
- Laporan: filter periode, omzet, jumlah transaksi, rata-rata transaksi, tren harian, produk teratas, dan ekspor CSV.
- Pengujian backend untuk transaksi berhasil/gagal, stok, satuan, CRUD produk, riwayat, dan laporan.

## Menjalankan di Windows

1. Install Python 3.10 atau lebih baru. Saat instalasi, aktifkan opsi **Add Python to PATH**.
2. Ekstrak folder proyek.
3. Klik dua kali `start_windows.bat`, atau buka terminal pada folder ini lalu jalankan:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   py -m pip install -r requirements.txt
   py run.py
   ```

4. Buka `http://127.0.0.1:5000` di browser.

`start_windows.bat` akan membuat virtual environment dan memasang Flask secara otomatis pada pemakaian pertama. Internet diperlukan hanya untuk instalasi Flask dan memuat Google Fonts; aplikasi inti tidak membutuhkan layanan eksternal.

## Menjalankan di macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

## Data awal

Database otomatis dibuat saat aplikasi pertama kali dijalankan. Sepuluh produk contoh akan dimasukkan jika tabel produk masih kosong. Menghapus `instance/minikasir.sqlite3` akan membuat ulang database dan data contoh pada peluncuran berikutnya.

Contoh barcode untuk uji coba:

- Air Mineral 600 ml: `8991002101011`
- Mi Instan Goreng: `8991002101035`
- Gula Pasir: `8991002101059`

Produk contoh dapat diubah atau dihapus melalui menu **Data Produk** (produk yang sudah masuk transaksi tidak dapat dihapus agar riwayat penjualan tetap utuh).

## Penerapan OOP

Implementasi domain ada di `app/models.py`:

- **Enkapsulasi:** stok produk disimpan dalam atribut privat `__stok` dan diakses melalui `get_stok()`, `set_stok()`, `tambah_stok()`, serta `kurangi_stok()` yang menjalankan validasi.
- **Inheritance:** `ProdukSatuan` dan `ProdukTimbang` mewarisi `Produk`.
- **Polymorphism:** keduanya mengimplementasikan `hitung_harga()` dengan aturan validasi satuan masing-masing.
- Class pendukung: `DaftarProduk`, `Keranjang`, `ItemKeranjang`, `Transaksi`, `DetailTransaksi`, `Pembayaran`, dan `Struk`.

## Aturan transaksi penting

Harga dan stok selalu dibaca ulang oleh backend dari database. Browser tidak dipercaya sebagai sumber harga. Checkout dijalankan di dalam `BEGIN IMMEDIATE` dan akan `ROLLBACK` apabila ada produk tidak ditemukan, jumlah tidak valid, stok kurang, atau pembayaran tidak cukup. Stok hanya berkurang setelah semua validasi berhasil dan transaksi beserta detailnya dapat disimpan.

Harga Rupiah disimpan sebagai bilangan bulat. Jumlah KG mendukung maksimal tiga angka desimal; PCS dan LUSIN harus bilangan bulat. Produk yang sudah memiliki detail transaksi tidak bisa dihapus supaya histori tetap konsisten.

## Pengujian otomatis

```bash
python -m unittest discover -s tests -v
```

Tes menggunakan database sementara dan tidak mengubah database aplikasi.

## Struktur proyek

```text
MiniKasir/
├── app/
│   ├── __init__.py
│   ├── db.py
│   ├── models.py
│   ├── routes.py
│   ├── services.py
│   ├── templates/
│   └── static/
│       ├── css/style.css
│       ├── js/
│       └── uploads/
├── instance/              # database SQLite otomatis dibuat di sini
├── tests/
├── requirements.txt
├── run.py
└── start_windows.bat
```

## Batasan versi proyek

- Aplikasi ini adalah demo POS satu toko / satu operator lokal; belum menggunakan autentikasi multi-user atau sinkronisasi cloud.
- Pembayaran yang disimulasikan adalah tunai. Integrasi payment gateway tidak termasuk.
- Barcode USB dapat digunakan seperti input keyboard. Kamera untuk barcode bergantung pada dukungan browser.
- Nama toko dan alamat pada struk adalah identitas demo yang dapat diedit di `app/templates/receipt.html`.
