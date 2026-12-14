/* Pemindai barcode berbasis kamera, dipakai di halaman Kasir dan Data Produk.
 * Memakai BarcodeDetector bawaan bila ada; bila tidak, memakai ZXing (vendor/zxing.min.js).
 * Pemakaian: MiniKasirScanner.open({ onResult: (kode) => { ... } })
 */
(() => {
  'use strict';
  const NATIVE_FORMATS = ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'itf', 'qr_code'];
  const baseScript = document.currentScript ? document.currentScript.src : '/static/js/scanner.js';

  let overlay, video, message;
  let stream = null;
  let token = 0;          // naik setiap open/close agar loop lama berhenti
  let onResult = null;

  function build() {
    if (overlay) return;
    overlay = document.createElement('div');
    overlay.className = 'scanner-modal';
    overlay.hidden = true;
    overlay.innerHTML =
      '<div class="scanner-card">' +
      '<button type="button" class="scanner-close" aria-label="Tutup">×</button>' +
      '<span class="section-kicker">BARCODE SCANNER</span>' +
      '<h3>Arahkan kamera ke barcode</h3>' +
      '<div class="scanner-frame"><video playsinline muted></video><div class="scanner-guide"><i></i></div></div>' +
      '<p class="scanner-message">Meminta akses kamera…</p>' +
      '<button type="button" class="button button-secondary button-small scanner-cancel">Batal, ketik manual</button>' +
      '</div>';
    document.body.appendChild(overlay);
    video = overlay.querySelector('video');
    message = overlay.querySelector('.scanner-message');
    overlay.querySelector('.scanner-close').addEventListener('click', close);
    overlay.querySelector('.scanner-cancel').addEventListener('click', close);
    overlay.addEventListener('click', e => { if (e.target === overlay) close(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !overlay.hidden) close(); });
  }

  function stopStream() {
    if (stream) stream.getTracks().forEach(t => t.stop());
    stream = null;
    if (video) video.srcObject = null;
  }

  function close() {
    token++;
    stopStream();
    if (overlay) overlay.hidden = true;
  }

  function finish(value) {
    const callback = onResult;
    close();
    try { if (navigator.vibrate) navigator.vibrate(80); } catch (_) { /* abaikan */ }
    if (callback) callback(String(value).trim());
  }

  function cameraErrorText(error) {
    const name = error && error.name;
    if (name === 'NotAllowedError' || name === 'SecurityError') {
      return 'Izin kamera ditolak. Buka Pengaturan HP → Aplikasi → MiniKasir → Izin → Kamera, lalu aktifkan. Atau ketik barcode secara manual.';
    }
    if (name === 'NotFoundError' || name === 'OverconstrainedError') {
      return 'Kamera tidak ditemukan di perangkat ini. Ketik barcode secara manual.';
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return 'Kamera tidak didukung di sini. Ketik barcode secara manual.';
    }
    return 'Kamera tidak dapat dibuka (' + (name || 'error') + '). Tutup aplikasi kamera lain lalu coba lagi, atau ketik manual.';
  }

  function loadZXing() {
    if (window.ZXing) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = new URL('vendor/zxing.min.js', baseScript).href;
      s.onload = resolve;
      s.onerror = () => reject(new Error('zxing gagal dimuat'));
      document.head.appendChild(s);
    });
  }

  // Mesin 1: BarcodeDetector bawaan browser
  async function nativeEngine() {
    const supported = await window.BarcodeDetector.getSupportedFormats();
    const formats = NATIVE_FORMATS.filter(f => supported.includes(f));
    if (!formats.length) throw new Error('tidak ada format');
    const detector = new window.BarcodeDetector({ formats });
    return async v => {
      const codes = await detector.detect(v);
      return codes.length ? codes[0].rawValue : null;
    };
  }

  // Mesin 2: ZXing (cadangan, jalan di semua WebView)
  async function zxingEngine() {
    await loadZXing();
    const Z = window.ZXing;
    const hints = new Map();
    hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [
      Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8, Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E,
      Z.BarcodeFormat.CODE_128, Z.BarcodeFormat.CODE_39, Z.BarcodeFormat.ITF, Z.BarcodeFormat.QR_CODE,
    ]);
    hints.set(Z.DecodeHintType.TRY_HARDER, true);
    const reader = new Z.MultiFormatReader();
    reader.setHints(hints);
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    return async v => {
      const w = v.videoWidth, h = v.videoHeight;
      if (!w || !h) return null;
      // baca area tengah saja (sesuai bingkai) supaya cepat
      const sw = Math.round(w * 0.8), sh = Math.round(h * 0.5);
      canvas.width = sw; canvas.height = sh;
      ctx.drawImage(v, Math.round((w - sw) / 2), Math.round((h - sh) / 2), sw, sh, 0, 0, sw, sh);
      try {
        const source = new Z.HTMLCanvasElementLuminanceSource(canvas);
        return reader.decode(new Z.BinaryBitmap(new Z.HybridBinarizer(source))).getText();
      } catch (_) {
        return null; // belum terbaca di frame ini
      }
    };
  }

  async function start(my) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      message.textContent = cameraErrorText(null);
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
    } catch (error) {
      if (my === token) message.textContent = cameraErrorText(error);
      return;
    }
    if (my !== token) { stopStream(); return; }
    video.srcObject = stream;
    try { await video.play(); } catch (_) { /* lanjut saja */ }

    let detect = null;
    if ('BarcodeDetector' in window) {
      try { detect = await nativeEngine(); } catch (_) { detect = null; }
    }
    if (!detect) {
      try { detect = await zxingEngine(); }
      catch (_) { if (my === token) message.textContent = 'Pemindai gagal dimuat. Ketik barcode secara manual.'; return; }
    }
    if (my !== token) return;
    message.textContent = 'Kamera aktif. Letakkan barcode di dalam bingkai, jaga jarak ± 10–20 cm.';

    const tick = async () => {
      if (my !== token) return;
      try {
        const value = await detect(video);
        if (value && my === token) { finish(value); return; }
      } catch (_) { /* frame berikutnya */ }
      setTimeout(tick, 120);
    };
    tick();
  }

  function open(options) {
    build();
    close();
    onResult = options && options.onResult;
    const my = ++token;
    message.textContent = 'Meminta akses kamera…';
    overlay.hidden = false;
    start(my);
  }

  window.MiniKasirScanner = { open, close };
})();
