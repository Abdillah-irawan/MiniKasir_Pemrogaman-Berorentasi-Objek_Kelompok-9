(() => {
  const modal = document.getElementById('productModal');
  if (!modal) return;
  const form = document.getElementById('productForm');
  const title = document.getElementById('productModalTitle');
  const unit = document.getElementById('productUnit');
  const stock = document.getElementById('productStock');
  const stockHelp = document.getElementById('stockHelp');
  const openButtons = [document.getElementById('openProductModal'), document.getElementById('emptyAddButton')].filter(Boolean);
  const closeButtons = [document.getElementById('closeProductModal'), document.getElementById('cancelProductModal')].filter(Boolean);

  function updateUnitRule() {
    const whole = unit.value !== 'KG';
    stock.step = whole ? '1' : '0.001';
    stockHelp.textContent = whole ? `Stok ${unit.value} harus bilangan bulat.` : 'Untuk kilogram, gunakan maksimal 3 angka di belakang koma.';
  }
  function openModal(product = null) {
    form.reset();
    document.getElementById('productId').value = '';
    title.textContent = product ? 'Edit informasi produk' : 'Tambah produk baru';
    if (product) {
      document.getElementById('productId').value = product.id;
      document.getElementById('productName').value = product.name || '';
      document.getElementById('productBarcode').value = product.barcode || '';
      document.getElementById('productCategory').value = product.category || 'Umum';
      document.getElementById('productPrice').value = product.price ?? 0;
      unit.value = product.unit || 'PCS';
      stock.value = product.stock ?? 0;
    } else {
      unit.value = 'PCS';
    }
    updateUnitRule();
    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-open');
    setTimeout(() => document.getElementById('productName').focus(), 50);
  }
  function closeModal() {
    modal.classList.remove('is-open');
    modal.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('modal-open');
  }
  openButtons.forEach(button => button.addEventListener('click', () => openModal()));
  closeButtons.forEach(button => button.addEventListener('click', closeModal));
  modal.addEventListener('click', event => { if (event.target === modal) closeModal(); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && modal.classList.contains('is-open')) closeModal(); });
  unit.addEventListener('change', updateUnitRule);
  document.querySelectorAll('.edit-product').forEach(button => {
    button.addEventListener('click', () => {
      try { openModal(JSON.parse(button.dataset.product)); }
      catch (error) { alert('Data produk tidak dapat dibaca. Muat ulang halaman lalu coba kembali.'); }
    });
  });
  // Alat scanner USB/Bluetooth mengetik kode lalu menekan Enter: jangan simpan form, pindah ke Kategori.
  document.getElementById('productBarcode').addEventListener('keydown', event => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    const next = document.getElementById('productCategory');
    if (next) next.focus();
  });
  const scanButton = document.getElementById('scanProductBarcode');
  if (scanButton) scanButton.addEventListener('click', () => {
    MiniKasirScanner.open({
      onResult: value => {
        const field = document.getElementById('productBarcode');
        field.value = value;
        field.dispatchEvent(new Event('input', { bubbles: true }));
        const next = document.getElementById('productCategory');
        if (next && !next.value) next.focus();
      }
    });
  });
  form.addEventListener('submit', event => {
    const value = Number(stock.value);
    if (!Number.isFinite(value) || value < 0 || (unit.value !== 'KG' && !Number.isInteger(value))) {
      event.preventDefault();
      alert(unit.value === 'KG' ? 'Stok harus angka nol atau lebih.' : `Stok ${unit.value} harus bilangan bulat dan tidak boleh minus.`);
      stock.focus();
    }
  });
})();
