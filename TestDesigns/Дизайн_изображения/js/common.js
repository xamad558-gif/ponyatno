/* Понятно · picture prototypes — shared helpers (no build step, opens from disk) */
(function () {
  'use strict';

  // Images the lesson uses. ih = height / width, needed for exact crops.
  var IMG = {
    cover:     { src: 'images/cover.webp',     ih: 0.5625, alt: 'أمير وآنا يلتقيان في بهو الجامعة' },
    auditoria: { src: 'images/auditoria.webp', ih: 0.5625, alt: 'قاعة دراسية فارغة: سبورة وطاولات ونافذة' },
    dek1:      { src: 'images/dekanat-1.webp', ih: 0.5625, alt: 'أمير يعطي بطاقته الجامعية لسكرتيرة العمادة' },
    dek2:      { src: 'images/dekanat-2.webp', ih: 0.5625, alt: 'السكرتيرة تبتسم وأمير يشكرها' },
    library:   { src: 'images/library.webp',   ih: 0.75,   alt: 'أمير يقرأ في مكتبة الجامعة' },
    dorm:      { src: 'images/dorm.webp',      ih: 0.75,   alt: 'غرفة في السكن الجامعي' },
    map:       { src: 'images/map.webp',       ih: 0.5625, alt: 'خريطة مرسومة لحرم الجامعة' }
  };

  var esc = function (s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  };

  // Word with its ending marked: pre + end; empty end = zero ending ∅.
  function word(pre, end, opts) {
    opts = opts || {};
    var e = end ? '<span class="end">' + esc(end) + '</span>'
                : (opts.noZero ? '' : '<span class="zero" title="نهاية صفرية">∅</span>');
    return '<span class="ru">' + esc(pre) + e + '</span>';
  }

  // Background crop centred on (cx, cy) in % of the image, magnified z times.
  // Works for any box aspect: the box keeps its own aspect-ratio from CSS.
  function crop(el, key, cx, cy, z) {
    var im = IMG[key];
    el.style.backgroundImage = 'url("' + im.src + '")';
    el.setAttribute('role', 'img');
    if (!z || z <= 1) {
      el.style.backgroundSize = 'cover';
      el.style.backgroundPosition = (cx == null ? 50 : cx) + '% ' + (cy == null ? 50 : cy) + '%';
      return;
    }
    var place = function () {
      var w = el.clientWidth || 1, h = el.clientHeight || 1, a = h / w;
      // scaled image size in box-width units
      var sw = z, sh = z * im.ih;
      if (sh < a) { sh = a; sw = a / im.ih; } // never leave empty bands
      var px = sw > 1 ? (cx / 100 * sw - 0.5) / (sw - 1) : 0.5;
      var py = sh > a ? (cy / 100 * sh - a / 2) / (sh - a) : 0.5;
      var cl = function (v) { return Math.max(0, Math.min(100, v * 100)); };
      el.style.backgroundSize = (sw * 100) + '% auto';
      el.style.backgroundPosition = cl(px) + '% ' + cl(py) + '%';
    };
    place();
    if (window.ResizeObserver) new ResizeObserver(place).observe(el);
  }

  // ---- Speech (ru-RU) with a silent fallback so sequences still play ----
  var voice = null, warned = false;
  function pickVoice() {
    if (!('speechSynthesis' in window)) return null;
    var vs = speechSynthesis.getVoices() || [];
    voice = vs.find(function (v) { return /^ru/i.test(v.lang); }) || null;
    return voice;
  }
  if ('speechSynthesis' in window) {
    pickVoice();
    speechSynthesis.onvoiceschanged = pickVoice;
  }
  function toast(msg) {
    var t = document.getElementById('toast');
    if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
    t.textContent = msg; t.dataset.on = 'true';
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.dataset.on = 'false'; }, 3200);
  }
  function speak(text, rate) {
    var clean = String(text).replace(/́/g, '').replace(/[⁦-⁩]/g, '');
    return new Promise(function (resolve) {
      var v = voice || pickVoice();
      if (!v) {
        if (!warned) { warned = true; toast('لا يوجد صوت روسي على هذا الجهاز، فيُعرض التتابع بلا صوت.'); }
        setTimeout(resolve, Math.max(900, clean.length * 70));
        return;
      }
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(clean);
      u.lang = 'ru-RU'; u.voice = v; u.rate = rate || 0.9;
      var done = false, fin = function () { if (!done) { done = true; resolve(); } };
      u.onend = fin; u.onerror = fin;
      setTimeout(fin, 1500 + clean.length * 160); // safety net
      speechSynthesis.speak(u);
    });
  }
  function stop() { if ('speechSynthesis' in window) speechSynthesis.cancel(); }

  var SPK = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>';

  // Shuffle with a seed so test runs are repeatable when needed.
  function shuffle(arr, seed) {
    var a = arr.slice(), s = seed || Date.now() % 100000;
    var rnd = function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }

  window.PN = { IMG: IMG, esc: esc, word: word, crop: crop, speak: speak, stop: stop, toast: toast, SPK: SPK, shuffle: shuffle };
})();
