/* Понятно · Параллель с изображениями — shared helpers. No build step; opens from disk. */
(function () {
  'use strict';

  var IMG = {
    cover:     { src: 'images/cover.webp',     ih: 0.5625, alt: 'أمير وآنا يلتقيان في بهو الجامعة' },
    auditoria: { src: 'images/auditoria.webp', ih: 0.5625, alt: 'قاعة دراسية: سبورة وطاولات ونافذة' },
    dek1:      { src: 'images/dekanat-1.webp', ih: 0.5625, alt: 'أمير يعطي بطاقته الجامعية لسكرتيرة العمادة' },
    dek2:      { src: 'images/dekanat-2.webp', ih: 0.5625, alt: 'السكرتيرة تبتسم وأمير يشكرها' },
    library:   { src: 'images/library.webp',   ih: 0.75,   alt: 'أمير يقرأ في مكتبة الجامعة' },
    dorm:      { src: 'images/dorm.webp',      ih: 0.75,   alt: 'غرفة في السكن الجامعي' },
    map:       { src: 'images/map.webp',       ih: 0.5625, alt: 'خريطة مرسومة لحرم الجامعة' }
  };

  // Where each lesson word is seen. [image, cx, cy, zoom]. null = abstract word, no picture on purpose.
  var PIC = {
    'университе́т': ['cover', 50, 45, 1],
    'декана́т': ['dek1', 55, 45, 1],
    'студе́нческий биле́т': ['dek1', 56, 80, 4],
    'ле́кция': null,
    'аудито́рия': ['auditoria', 50, 50, 1],
    'библиоте́ка': ['library', 50, 50, 1],
    'спра́вка': ['dek1', 68, 92, 3.2],
    'общежи́тие': ['dorm', 50, 50, 1],
    'тетра́дь': ['cover', 36, 82, 4],
    'окно́': ['auditoria', 75, 33, 3]
  };

  // The classroom picture: objects with hotspot coordinates in % of the image.
  var SCENE = [
    { pre: 'двер', end: 'ь', g: 'ж', ar: 'باب', x: 9, y: 45 },
    { pre: 'доск', end: 'а́', g: 'ж', ar: 'سبورة', x: 33, y: 37 },
    { pre: 'час', end: 'ы́', g: 'мн', ar: 'ساعة حائط', x: 38.5, y: 21.5, note: 'تأتي بصيغة الجمع دائمًا.' },
    { pre: 'окн', end: 'о́', g: 'ср', ar: 'نافذة', x: 75, y: 33 },
    { pre: 'ноутбу́к', end: '', g: 'м', ar: 'حاسوب محمول', x: 44.5, y: 50.5 },
    { pre: 'стол', end: '', g: 'м', ar: 'طاولة', x: 51, y: 57 },
    { pre: 'рюкза́к', end: '', g: 'м', ar: 'حقيبة ظهر', x: 69, y: 60 },
    { pre: 'кни́г', end: 'а', g: 'ж', ar: 'كتاب', x: 43, y: 64.5 },
    { pre: 'стул', end: '', g: 'м', ar: 'كرسي', x: 63, y: 69.5 },
    { pre: 'па́рт', end: 'а', g: 'ж', ar: 'طاولة دراسية', x: 22, y: 78 }
  ];

  var esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  };
  var plain = function (t) { return String(t).replace(/́/g, '').replace(/[⁦-⁩]/g, ''); };

  function word(pre, end, noZero) {
    var e = end ? '<span class="end">' + esc(end) + '</span>' : (noZero ? '' : '<span class="zero" title="نهاية صفرية">∅</span>');
    return '<span class="ru">' + esc(pre) + e + '</span>';
  }
  function picFor(full) { return Object.prototype.hasOwnProperty.call(PIC, full) ? PIC[full] : undefined; }
  // HTML for a crop box. cls: extra classes. Returns '' when there is no picture.
  function ph(c, cls, label) {
    if (!c) return '';
    return '<span class="ph ' + (cls || '') + '" data-crop="' + c.join(',') + '" role="img" aria-label="' + esc(label || IMG[c[0]].alt) + '"></span>';
  }

  function crop(el, key, cx, cy, z) {
    var im = IMG[key];
    el.style.backgroundImage = 'url("' + im.src + '")';
    if (!z || z <= 1) {
      el.style.backgroundSize = 'cover';
      el.style.backgroundPosition = cx + '% ' + cy + '%';
      return;
    }
    var place = function () {
      var w = el.clientWidth || 1, h = el.clientHeight || 1, a = h / w;
      var sw = z, sh = z * im.ih;
      if (sh < a) { sh = a; sw = a / im.ih; }
      var px = sw > 1 ? (cx / 100 * sw - 0.5) / (sw - 1) : 0.5;
      var py = sh > a ? (cy / 100 * sh - a / 2) / (sh - a) : 0.5;
      var cl = function (v) { return Math.max(0, Math.min(100, v * 100)); };
      el.style.backgroundSize = (sw * 100) + '% auto';
      el.style.backgroundPosition = cl(px) + '% ' + cl(py) + '%';
    };
    place();
    if (window.ResizeObserver && !el._ro) { el._ro = new ResizeObserver(place); el._ro.observe(el); }
  }

  // ---- Speech ----
  var warned = false;
  function voice() {
    if (!('speechSynthesis' in window)) return null;
    var vs = speechSynthesis.getVoices() || [];
    for (var i = 0; i < vs.length; i++) if (/^ru/i.test(vs[i].lang)) return vs[i];
    return null;
  }
  if ('speechSynthesis' in window) { speechSynthesis.getVoices(); speechSynthesis.onvoiceschanged = function () {}; }
  function toast(msg) {
    var t = document.getElementById('toast');
    if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
    t.textContent = msg; t.dataset.on = 'true';
    clearTimeout(toast._t); toast._t = setTimeout(function () { t.dataset.on = 'false'; }, 3500);
  }
  function speak(text, rate) {
    var clean = plain(text);
    return new Promise(function (resolve) {
      var v = voice();
      if (!v) {
        if (!warned) { warned = true; toast('لا يوجد صوت روسي في هذا المتصفح، فيُعرض التتابع بلا صوت.'); }
        setTimeout(resolve, Math.max(700, clean.length * 60));
        return;
      }
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(clean);
      u.lang = 'ru-RU'; u.voice = v; u.rate = rate || 0.9;
      var done = false, fin = function () { if (!done) { done = true; resolve(); } };
      u.onend = fin; u.onerror = fin;
      setTimeout(fin, 2000 + clean.length * 170);
      speechSynthesis.speak(u);
    });
  }
  function stop() { try { if ('speechSynthesis' in window) speechSynthesis.cancel(); } catch (e) {} }

  var SPK = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z"></path><path d="M16.5 8.5a5 5 0 0 1 0 7"></path></svg>';
  var PLAY = '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"></path></svg>';

  function shuffle(arr, seed) {
    var a = arr.slice(), s = seed || (Date.now() % 100000) + 1;
    var rnd = function () { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }

  // ---- Tiny view runtime: re-render HTML, keep focus, wire data-act ----
  // <button data-act="name" data-arg="x">, inputs use data-ev="input".
  function mount(root, view, acts, after) {
    function render() {
      var a = document.activeElement, id = a && a.id, ss = null, se = null;
      try { ss = a.selectionStart; se = a.selectionEnd; } catch (e) {}
      root.innerHTML = view();
      root.querySelectorAll('[data-act]').forEach(function (el) {
        var ev = el.dataset.ev || 'click';
        el.addEventListener(ev, function (e) {
          var f = acts[el.dataset.act];
          if (f) f(el.dataset.arg, el, e);
        });
      });
      root.querySelectorAll('[data-crop]').forEach(function (el) {
        var c = el.dataset.crop.split(',');
        crop(el, c[0], +c[1], +c[2], +c[3]);
      });
      if (id) {
        var n = document.getElementById(id);
        if (n && n !== document.activeElement) { n.focus({ preventScroll: true }); try { if (ss != null) n.setSelectionRange(ss, se); } catch (e) {} }
      }
      if (after) after();
    }
    render();
    return render;
  }

  function header(active) {
    var L = [['01-home.html', 'الرئيسية'], ['02-lesson.html', 'الدروس'], ['03-vocabulary.html', 'المفردات'], ['04-verb.html', 'الأفعال'], ['05-grammar.html', 'القواعد'], ['07-review-mobile.html', 'المراجعة']];
    return '<header class="mast"><nav aria-label="التنقّل الرئيسي">' +
      L.map(function (l) { return '<a href="' + l[0] + '"' + (l[0] === active ? ' aria-current="page"' : '') + '>' + l[1] + '</a>'; }).join('') +
      '</nav><div class="duo" aria-label="Понятно — مفهوم"><span class="a">مفهوم</span><span class="sp"></span><span class="r">Понятно</span></div>' +
      '<div class="end-side"><a href="index.html" style="font-size:13px;color:var(--on-shell2)">كل الشاشات</a><span class="who" aria-hidden="true">ح</span></div></header>';
  }

  window.PN = { IMG: IMG, PIC: PIC, SCENE: SCENE, esc: esc, plain: plain, word: word, picFor: picFor, ph: ph, crop: crop,
    speak: speak, stop: stop, toast: toast, SPK: SPK, PLAY: PLAY, shuffle: shuffle, mount: mount, header: header };
})();
