(() => {
  const initialProducts = Array.isArray(window.MINIKASIR_PRODUCTS) ? window.MINIKASIR_PRODUCTS : [];
  let products = initialProducts;
  let activeCategory = '';
  const cart = new Map();
  const grid = document.getElementById('posProductGrid');
  const searchInput = document.getElementById('productSearch');
  const cartList = document.getElementById('cartList');
  const amountInput = document.getElementById('amountPaid');
  const checkoutButton = document.getElementById('checkoutButton');
  const paymentMessage = document.getElementById('paymentMessage');
  let searchTimer = null;

  const clean = value => escapeHTML(value);
  const productById = id => products.find(p => Number(p.id) === Number(id)) || initialProducts.find(p => Number(p.id) === Number(id));
  const qtyFormat = value => Number(value).toLocaleString('id-ID', {maximumFractionDigits: 3});
  const unitQty = product => product.unit === 'KG' ? '0.001' : '1';

  function renderProducts(list) {
    grid.innerHTML = '';
    document.getElementById('catalogCount').textContent = `${list.length} produk`;
    document.getElementById('catalogEmpty').hidden = list.length > 0;
    list.forEach((p, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'pos-product-card';
      button.dataset.productId = p.id;
      const visual = document.createElement('div');
      visual.className = `pos-product-visual visual-${index % 6}`;
      if (p.photo) {
        const img = document.createElement('img'); img.src = `/static/uploads/${encodeURIComponent(p.photo)}`; img.alt = p.name; visual.appendChild(img);
      } else {
        const initial = document.createElement('span'); initial.textContent = (p.name || '?').trim().charAt(0).toUpperCase(); visual.appendChild(initial);
        const category = document.createElement('small'); category.textContent = p.category.toUpperCase(); visual.appendChild(category);
      }
      const plus = document.createElement('i'); plus.textContent = '+'; visual.appendChild(plus);
      const info = document.createElement('div'); info.className = 'pos-product-info';
      const name = document.createElement('b'); name.textContent = p.name;
      const price = document.createElement('span'); price.textContent = `${fmtIDR(p.price)} / ${p.unit}`;
      const stock = document.createElement('small'); stock.className = Number(p.stock) <= 2 ? 'pos-stock pos-stock-low' : 'pos-stock'; stock.textContent = `Stok ${qtyFormat(p.stock)} ${p.unit}`;
      info.append(name, price, stock); button.append(visual, info);
      if (Number(p.stock) <= 0) { button.disabled = true; button.classList.add('out-of-stock'); }
      button.addEventListener('click', () => addToCart(p.id));
      grid.appendChild(button);
    });
  }

  async function refreshProducts() {
    const query = searchInput.value.trim();
    const params = new URLSearchParams();
    if (query) params.set('q', query);
    if (activeCategory) params.set('category', activeCategory);
    try {
      const response = await fetch(`/api/products?${params.toString()}`, {headers: {'Accept':'application/json'}});
      if (!response.ok) throw new Error('Gagal memuat katalog');
      products = await response.json();
      renderProducts(products);
    } catch (error) {
      // Keep the initial server-rendered catalogue usable when the API is unavailable.
      const filtered = initialProducts.filter(p => (!activeCategory || p.category === activeCategory) && (!query || `${p.name} ${p.barcode} ${p.category}`.toLowerCase().includes(query.toLowerCase())));
      products = initialProducts; renderProducts(filtered);
      paymentMessage.textContent = 'Katalog lokal ditampilkan. Periksa koneksi aplikasi bila pencarian gagal.';
    }
  }

  function addToCart(id) {
    const p = productById(id);
    if (!p) { showMessage('Produk tidak ditemukan. Muat ulang katalog.', 'error'); return; }
    const stock = Number(p.stock);
    if (stock <= 0) { showMessage(`${p.name} sedang habis.`, 'error'); return; }
    const existing = cart.get(Number(id));
    const next = existing ? existing.quantity + (p.unit === 'KG' ? 0.5 : 1) : (p.unit === 'KG' ? 0.5 : 1);
    if (next > stock + 1e-9) { showMessage(`Stok ${p.name} hanya ${qtyFormat(stock)} ${p.unit}.`, 'error'); return; }
    cart.set(Number(id), {product: p, quantity: next});
    renderCart();
    showMessage(`${p.name} ditambahkan ke keranjang.`, 'success');
  }

  function updateQuantity(id, value) {
    const item = cart.get(Number(id));
    if (!item) return;
    const qty = Number(value);
    const product = item.product;
    if (!Number.isFinite(qty) || qty <= 0) { showMessage('Jumlah harus lebih dari nol.', 'error'); renderCart(); return; }
    if (product.unit !== 'KG' && !Number.isInteger(qty)) { showMessage(`Jumlah ${product.unit} harus bilangan bulat.`, 'error'); renderCart(); return; }
    if (product.unit === 'KG' && Number(qty.toFixed(3)) !== qty) { showMessage('Berat maksimal 3 angka di belakang koma.', 'error'); renderCart(); return; }
    if (qty > Number(product.stock)) { showMessage(`Stok hanya ${qtyFormat(product.stock)} ${product.unit}.`, 'error'); renderCart(); return; }
    item.quantity = qty; renderCart();
  }

  function calculateTotal() {
    let total = 0;
    cart.forEach(item => { total += Math.round(Number(item.product.price) * item.quantity); });
    return total;
  }

  function renderCart() {
    const entries = Array.from(cart.entries());
    document.getElementById('cartCount').textContent = entries.reduce((n, [, item]) => n + 1, 0);
    if (!entries.length) {
      cartList.innerHTML = '<div class="cart-empty"><div class="cart-empty-illustration">🛍</div><b>Keranjang masih kosong</b><span>Pilih produk dari katalog<br>untuk memulai transaksi.</span></div>';
    } else {
      cartList.innerHTML = entries.map(([id, item]) => {
        const p = item.product;
        const subtotal = Math.round(Number(p.price) * item.quantity);
        return `<div class="cart-item" data-cart-id="${id}"><div class="cart-item-main"><div class="cart-item-mark">${clean((p.name || '?').charAt(0).toUpperCase())}</div><div class="cart-item-copy"><b>${clean(p.name)}</b><small>${fmtIDR(p.price)} / ${clean(p.unit)}</small></div><button type="button" class="cart-remove" data-action="remove" aria-label="Hapus ${clean(p.name)}">×</button></div><div class="cart-item-bottom"><div class="quantity-control"><button type="button" data-action="minus" aria-label="Kurangi">−</button><input type="number" min="${unitQty(p)}" step="${unitQty(p)}" max="${Number(p.stock)}" value="${item.quantity}" data-action="quantity" aria-label="Jumlah ${clean(p.name)}"><button type="button" data-action="plus" aria-label="Tambah">+</button></div><strong>${fmtIDR(subtotal)}</strong></div></div>`;
      }).join('');
    }
    const total = calculateTotal();
    document.getElementById('cartSubtotal').textContent = fmtIDR(total);
    document.getElementById('cartTotal').textContent = fmtIDR(total);
    updatePaymentState();
  }

  function updatePaymentState() {
    const total = calculateTotal();
    const paid = Number(amountInput.value || 0);
    const change = paid - total;
    document.getElementById('changeAmount').textContent = fmtIDR(Math.max(0, change));
    const valid = cart.size > 0 && Number.isInteger(paid) && paid >= total && total > 0;
    checkoutButton.disabled = !valid;
    if (!cart.size) showMessage('Masukkan produk ke keranjang untuk memulai pembayaran.', 'neutral');
    else if (!amountInput.value) showMessage('Masukkan nominal pembayaran pelanggan.', 'neutral');
    else if (paid < total) showMessage(`Pembayaran kurang ${fmtIDR(total - paid)}.`, 'error');
    else if (!Number.isInteger(paid)) showMessage('Nominal pembayaran harus berupa Rupiah bulat.', 'error');
    else showMessage(`Kembalian pelanggan ${fmtIDR(change)}. Siap diproses.`, 'success');
  }

  function showMessage(message, type = 'neutral') {
    paymentMessage.textContent = message;
    paymentMessage.className = `payment-message ${type === 'error' ? 'message-error' : type === 'success' ? 'message-success' : ''}`;
  }

  cartList.addEventListener('click', event => {
    const button = event.target.closest('button[data-action]');
    if (!button) return;
    const row = button.closest('[data-cart-id]');
    const id = Number(row?.dataset.cartId);
    const item = cart.get(id);
    if (!item) return;
    if (button.dataset.action === 'remove') cart.delete(id);
    if (button.dataset.action === 'minus') updateQuantity(id, item.quantity - (item.product.unit === 'KG' ? 0.1 : 1));
    if (button.dataset.action === 'plus') updateQuantity(id, item.quantity + (item.product.unit === 'KG' ? 0.1 : 1));
    renderCart();
  });
  cartList.addEventListener('change', event => {
    if (event.target.dataset.action === 'quantity') updateQuantity(Number(event.target.closest('[data-cart-id]').dataset.cartId), event.target.value);
  });
  amountInput.addEventListener('input', updatePaymentState);
  document.getElementById('clearCart').addEventListener('click', () => {
    if (!cart.size) return;
    if (confirm('Kosongkan semua barang di keranjang?')) { cart.clear(); amountInput.value = ''; renderCart(); }
  });
  checkoutButton.addEventListener('click', async () => {
    if (checkoutButton.disabled) return;
    const original = checkoutButton.innerHTML;
    checkoutButton.disabled = true;
    checkoutButton.innerHTML = '<span class="button-spinner"></span> Menyimpan transaksi…';
    try {
      const response = await fetch('/api/checkout', {
        method: 'POST', headers: {'Content-Type':'application/json', 'Accept':'application/json'},
        body: JSON.stringify({items: Array.from(cart.entries()).map(([id, item]) => ({product_id:id, quantity:item.quantity})), amount_paid: Number(amountInput.value)})
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.message || 'Transaksi gagal diproses.');
      window.location.href = result.redirect;
    } catch (error) {
      showMessage(error.message || 'Terjadi kesalahan. Coba kembali.', 'error');
      checkoutButton.innerHTML = original;
      updatePaymentState();
    }
  });

  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimer); searchTimer = setTimeout(refreshProducts, 180);
  });
  searchInput.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      const barcode = searchInput.value.trim();
      const exact = initialProducts.find(p => p.barcode && p.barcode === barcode);
      if (exact) { addToCart(exact.id); searchInput.value = ''; refreshProducts(); }
      else if (products.length === 1) { addToCart(products[0].id); searchInput.value = ''; refreshProducts(); }
    }
  });
  document.getElementById('categoryTabs').addEventListener('click', event => {
    const tab = event.target.closest('[data-category]');
    if (!tab) return;
    activeCategory = tab.dataset.category;
    document.querySelectorAll('.category-tab').forEach(button => button.classList.toggle('active', button === tab));
    refreshProducts();
  });
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !['INPUT','TEXTAREA'].includes(document.activeElement.tagName)) { event.preventDefault(); searchInput.focus(); }
    if (event.key === 'F2') { event.preventDefault(); searchInput.focus(); }
  });

  // Scan barcode lewat kamera (modul bersama scanner.js; USB scanner tetap bisa lewat kolom pencarian).
  document.getElementById('scanBarcodeButton').addEventListener('click', () => {
    MiniKasirScanner.open({
      onResult: value => {
        searchInput.value = value; refreshProducts();
        const match = initialProducts.find(p => p.barcode === value);
        if (match) addToCart(match.id); else showMessage(`Barcode ${value} belum terdaftar.`, 'error');
      }
    });
  });
  renderProducts(initialProducts);
  renderCart();
})();
