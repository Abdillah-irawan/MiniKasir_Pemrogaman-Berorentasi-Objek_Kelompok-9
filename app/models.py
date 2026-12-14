"""Domain models for MiniKasir. Business rules live here, not in the browser."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable


MONEY = Decimal("1")
QTY_STEP = Decimal("0.001")


def as_decimal(value, field_name: str = "Nilai") -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field_name} harus berupa angka yang valid.")
    if not result.is_finite():
        raise ValueError(f"{field_name} tidak valid.")
    return result


def rupiah(value: int | Decimal) -> int:
    return int(Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP))


class Produk:
    """Base product. Stock is encapsulated and can only change through methods."""

    def __init__(self, nama: str, harga: int, stok, satuan: str = "PCS", **metadata):
        nama = str(nama).strip()
        if not nama:
            raise ValueError("Nama produk wajib diisi.")
        harga = int(harga)
        if harga < 0:
            raise ValueError("Harga tidak boleh negatif.")
        self.nama = nama
        self.harga = harga
        self.satuan = str(satuan).upper()
        self.barcode = metadata.get("barcode", "")
        self.kategori = metadata.get("kategori", "Umum")
        self.id = metadata.get("id")
        self.foto = metadata.get("foto")
        self.__stok = Decimal("0")
        self.set_stok(stok)

    def get_stok(self) -> Decimal:
        return self.__stok

    def set_stok(self, jumlah) -> None:
        jumlah = as_decimal(jumlah, "Stok")
        if jumlah < 0:
            raise ValueError("Stok tidak boleh minus.")
        if self.satuan in {"PCS", "LUSIN"} and jumlah != jumlah.to_integral_value():
            raise ValueError(f"Stok untuk satuan {self.satuan} harus bilangan bulat.")
        self.__stok = jumlah.quantize(QTY_STEP)

    def kurangi_stok(self, jumlah) -> None:
        jumlah = self.validasi_jumlah(jumlah)
        if jumlah > self.__stok:
            raise ValueError(f"Stok {self.nama} tidak mencukupi. Tersedia {self.format_qty(self.__stok)} {self.satuan}.")
        self.__stok = (self.__stok - jumlah).quantize(QTY_STEP)

    def tambah_stok(self, jumlah) -> None:
        jumlah = self.validasi_jumlah(jumlah)
        self.__stok = (self.__stok + jumlah).quantize(QTY_STEP)

    def validasi_jumlah(self, jumlah) -> Decimal:
        jumlah = as_decimal(jumlah, "Jumlah")
        if jumlah <= 0:
            raise ValueError("Jumlah pembelian harus lebih dari 0.")
        if self.satuan in {"PCS", "LUSIN"} and jumlah != jumlah.to_integral_value():
            raise ValueError(f"Jumlah produk {self.satuan} harus bilangan bulat.")
        if self.satuan == "KG" and jumlah.as_tuple().exponent < -3:
            raise ValueError("Berat maksimal menggunakan 3 angka di belakang koma.")
        return jumlah.quantize(QTY_STEP)

    def hitung_harga(self, jumlah) -> int:
        """Polymorphic contract implemented by child classes."""
        raise NotImplementedError("Setiap jenis produk harus mengimplementasikan hitung_harga().")

    @staticmethod
    def format_qty(value) -> str:
        return f"{Decimal(value):f}".rstrip("0").rstrip(".") if "." in f"{Decimal(value):f}" else str(value)


class ProdukSatuan(Produk):
    """Products sold in whole units (PCS or LUSIN)."""

    def __init__(self, nama, harga, stok, satuan="PCS", **metadata):
        satuan = str(satuan).upper()
        if satuan not in {"PCS", "LUSIN"}:
            raise ValueError("ProdukSatuan hanya mendukung PCS atau LUSIN.")
        super().__init__(nama, harga, stok, satuan, **metadata)

    def hitung_harga(self, jumlah) -> int:
        qty = self.validasi_jumlah(jumlah)
        return rupiah(Decimal(self.harga) * qty)


class ProdukTimbang(Produk):
    """Products sold by weight in kilograms."""

    def __init__(self, nama, harga, stok, satuan="KG", **metadata):
        if str(satuan).upper() != "KG":
            raise ValueError("ProdukTimbang menggunakan satuan KG.")
        super().__init__(nama, harga, stok, "KG", **metadata)

    def hitung_harga(self, jumlah) -> int:
        qty = self.validasi_jumlah(jumlah)
        return rupiah(Decimal(self.harga) * qty)


def produk_dari_row(row) -> Produk:
    """Factory: select concrete class based on its unit."""
    data = dict(row)
    common = {
        "barcode": data.get("barcode", ""),
        "kategori": data.get("category", "Umum"),
        "id": data.get("id"),
        "foto": data.get("photo"),
    }
    unit = data.get("unit", "PCS").upper()
    if unit == "KG":
        return ProdukTimbang(data["name"], data["price"], data["stock"], "KG", **common)
    return ProdukSatuan(data["name"], data["price"], data["stock"], unit, **common)


class DaftarProduk:
    def __init__(self, produk: Iterable[Produk] | None = None):
        self._produk = list(produk or [])

    def tambah(self, produk: Produk) -> None:
        if any(item.id == produk.id and produk.id is not None for item in self._produk):
            raise ValueError("Produk sudah ada di daftar.")
        self._produk.append(produk)

    def cari(self, kata_kunci: str) -> list[Produk]:
        kata_kunci = kata_kunci.casefold().strip()
        return [p for p in self._produk if kata_kunci in p.nama.casefold() or kata_kunci in p.barcode.casefold()]

    def semua(self) -> list[Produk]:
        return list(self._produk)


class ItemKeranjang:
    def __init__(self, produk: Produk, jumlah):
        self.produk = produk
        self.jumlah = produk.validasi_jumlah(jumlah)

    def hitung_subtotal(self) -> int:
        return self.produk.hitung_harga(self.jumlah)


class Keranjang:
    def __init__(self):
        self._items: dict[int, ItemKeranjang] = {}

    def tambah(self, produk: Produk, jumlah=1) -> None:
        item_id = produk.id
        if item_id is None:
            raise ValueError("Produk harus memiliki ID sebelum dimasukkan ke keranjang.")
        qty = produk.validasi_jumlah(jumlah)
        if item_id in self._items:
            qty += self._items[item_id].jumlah
        if qty > produk.get_stok():
            raise ValueError(f"Stok {produk.nama} tidak mencukupi.")
        self._items[item_id] = ItemKeranjang(produk, qty)

    def hapus(self, produk_id: int) -> None:
        self._items.pop(int(produk_id), None)

    def total(self) -> int:
        return sum(item.hitung_subtotal() for item in self._items.values())

    def items(self) -> list[ItemKeranjang]:
        return list(self._items.values())

    def kosongkan(self) -> None:
        self._items.clear()


class Pembayaran:
    def __init__(self, total: int, uang_diterima: int):
        self.total = int(total)
        self.uang_diterima = int(uang_diterima)
        if self.total < 0 or self.uang_diterima < 0:
            raise ValueError("Nominal pembayaran tidak boleh negatif.")
        if self.uang_diterima < self.total:
            raise ValueError(f"Uang pembayaran kurang Rp{self.total - self.uang_diterima:,}.")
        self.kembalian = self.uang_diterima - self.total


class DetailTransaksi:
    def __init__(self, nama_produk: str, harga: int, jumlah, satuan: str, subtotal: int):
        self.nama_produk = nama_produk
        self.harga = int(harga)
        self.jumlah = Decimal(str(jumlah))
        self.satuan = satuan
        self.subtotal = int(subtotal)


class Transaksi:
    def __init__(self, kode: str, details: list[DetailTransaksi], pembayaran: Pembayaran, created_at: str):
        if not details:
            raise ValueError("Transaksi harus memiliki minimal satu produk.")
        self.kode = kode
        self.details = details
        self.pembayaran = pembayaran
        self.created_at = created_at
        self.total = sum(item.subtotal for item in details)
        if self.total != pembayaran.total:
            raise ValueError("Total transaksi dan pembayaran tidak cocok.")


class Struk:
    """Receipt formatter. Rendering is handled by the Flask receipt template."""
    def __init__(self, transaksi: Transaksi, nama_toko: str = "MiniKasir"):
        self.transaksi = transaksi
        self.nama_toko = nama_toko

    def ringkasan(self) -> dict:
        return {
            "nama_toko": self.nama_toko,
            "kode": self.transaksi.kode,
            "tanggal": self.transaksi.created_at,
            "total": self.transaksi.total,
            "uang_diterima": self.transaksi.pembayaran.uang_diterima,
            "kembalian": self.transaksi.pembayaran.kembalian,
            "items": self.transaksi.details,
        }
