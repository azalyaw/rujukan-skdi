/* Rujukan SKDI: tema, pintasan "/", pencarian, dan filter beranda. Tanpa pustaka luar. */
(function () {
  'use strict';

  var root = document.documentElement;

  /* ---------- Tema terang/gelap ---------- */
  var tombolTema = document.querySelector('[data-tema-tombol]');
  function temaAktif() {
    return root.getAttribute('data-tema') ||
      (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'gelap' : 'terang');
  }
  if (tombolTema) {
    tombolTema.addEventListener('click', function () {
      var baru = temaAktif() === 'gelap' ? 'terang' : 'gelap';
      root.setAttribute('data-tema', baru);
      try { localStorage.setItem('tema', baru); } catch (e) { /* abaikan */ }
    });
  }

  /* ---------- Pintasan: tekan "/" untuk mencari ---------- */
  document.addEventListener('keydown', function (e) {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target;
    var tag = t && t.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
    var kotak = document.getElementById('cari') || document.querySelector('.cari-kecil input');
    if (kotak) { e.preventDefault(); kotak.focus(); }
  });

  /* ---------- Beranda: pencarian dan filter ---------- */
  var daftar = document.querySelector('[data-daftar]');
  var ul = daftar && daftar.querySelector('[data-indeks]');
  if (!daftar || !ul) return;

  var base = document.body.getAttribute('data-base') || '';
  var baris = Array.prototype.slice.call(ul.querySelectorAll('.baris'));
  var kotak = document.getElementById('cari');
  var pilihSistem = document.getElementById('sistem');
  var cekUbah = document.getElementById('berubah');
  var radios = Array.prototype.slice.call(document.querySelectorAll('input[name="versi"]'));
  var anak = Array.prototype.slice.call(document.querySelectorAll('.anak'));
  var hitung = document.querySelector('[data-hitung]');
  var kosong = document.querySelector('[data-kosong]');
  var tombolReset = Array.prototype.slice.call(document.querySelectorAll('[data-reset]'));
  var VERSI = ['2012', '2019', '2026'];
  var LEVELS = ['1', '2', '3A', '3B', '4A'];
  var VERSI_AWAL = daftar.getAttribute('data-versi');

  var state = { q: '', sistem: '', versi: VERSI_AWAL, level: new Set(), berubah: false };
  var badan = null;      // id -> teks isi (sudah dinormalisasi)
  var memuat = false;

  baris.forEach(function (li, i) { li._urut = i; li._skor = 0; });

  function norm(s) {
    return (s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  }
  function kunci(v) { return v.slice(2); }

  function muatBadan() {
    if (badan || memuat) return;
    memuat = true;
    fetch(base + '/indeks-pencarian.json')
      .then(function (r) { return r.json(); })
      .then(function (d) { badan = d; terapkan(); })
      .catch(function () { memuat = false; });
  }

  /* Baca keadaan dari alamat (agar tautan bisa dibagikan) */
  var p = new URLSearchParams(window.location.search);
  if (p.get('q')) state.q = p.get('q');
  if (p.get('sistem')) state.sistem = p.get('sistem');
  if (VERSI.indexOf(p.get('versi')) > -1) state.versi = p.get('versi');
  if (p.get('level')) {
    p.get('level').split(',').forEach(function (l) {
      l = l.trim().toUpperCase();
      if (LEVELS.indexOf(l) > -1) state.level.add(l);
    });
  }
  if (p.get('berubah') === '1') state.berubah = true;

  function sinkronUI() {
    if (kotak) kotak.value = state.q;
    if (pilihSistem) {
      pilihSistem.value = state.sistem;
      if (pilihSistem.value !== state.sistem) { state.sistem = ''; pilihSistem.value = ''; }
    }
    radios.forEach(function (r) { r.checked = r.value === state.versi; });
    if (cekUbah) {
      cekUbah.checked = state.berubah && state.versi !== '2012';
      cekUbah.disabled = state.versi === '2012';
    }
    anak.forEach(function (b) { b.setAttribute('aria-pressed', state.level.has(b.dataset.level) ? 'true' : 'false'); });
    daftar.setAttribute('data-versi', state.versi);
  }

  function simpanAlamat() {
    var u = new URLSearchParams();
    if (state.q) u.set('q', state.q);
    if (state.sistem) u.set('sistem', state.sistem);
    if (state.versi !== VERSI_AWAL) u.set('versi', state.versi);
    if (state.level.size) u.set('level', Array.from(state.level).join(','));
    if (state.berubah && state.versi !== '2012') u.set('berubah', '1');
    var s = u.toString();
    try { history.replaceState(null, '', window.location.pathname + (s ? '?' + s : '')); } catch (e) { /* abaikan */ }
  }

  function terapkan() {
    var v = state.versi;
    var k = 'l' + kunci(v);
    var c = 'c' + kunci(v);
    var tokens = norm(state.q).split(' ').filter(Boolean);
    if (tokens.length) muatBadan();

    var tampil = 0;
    var hitungLevel = { '1': 0, '2': 0, '3A': 0, '3B': 0, '4A': 0 };

    baris.forEach(function (li) {
      var d = li.dataset;
      var cocok = true;
      var skor = 0;

      if (state.sistem && d.sistem !== state.sistem) cocok = false;
      if (cocok && state.berubah && v !== '2012' && d[c] !== '1') cocok = false;

      if (cocok && tokens.length) {
        var isi = badan ? (badan[d.id] || '') : '';
        for (var i = 0; i < tokens.length; i++) {
          var t = tokens[i];
          var s = 0;
          if (d.nt.indexOf(t) === 0) s = 100;
          else if (d.nt.indexOf(t) > -1) s = 60;
          else if (d.na.indexOf(t) > -1) s = 40;
          else if (isi.indexOf(t) > -1) s = 10;
          if (!s) { cocok = false; break; }
          skor += s;
        }
      }
      li._skor = skor;

      if (cocok && hitungLevel[d[k]] !== undefined) hitungLevel[d[k]]++;
      var lolos = cocok && (state.level.size === 0 || state.level.has(d[k]));
      li.hidden = !lolos;
      if (lolos) tampil++;
    });

    /* Urutan: kalau sedang mencari, yang paling relevan di atas */
    baris.slice().sort(function (a, b) {
      if (tokens.length && b._skor !== a._skor) return b._skor - a._skor;
      return a._urut - b._urut;
    }).forEach(function (li) { ul.appendChild(li); });

    anak.forEach(function (b) {
      var n = b.querySelector('.anak-n');
      if (n) n.textContent = hitungLevel[b.dataset.level];
    });

    if (hitung) hitung.textContent = 'Menampilkan ' + tampil + ' dari ' + baris.length + ' penyakit';
    if (kosong) kosong.hidden = tampil !== 0;

    var aktif = !!(state.q || state.sistem || state.level.size || (state.berubah && v !== '2012'));
    tombolReset.forEach(function (t) {
      if (!t.closest('[data-kosong]')) t.hidden = !aktif;
    });

    simpanAlamat();
  }

  /* ---------- Peristiwa ---------- */
  var tunda = null;
  if (kotak) {
    kotak.addEventListener('focus', muatBadan, { once: true });
    kotak.addEventListener('input', function () {
      state.q = kotak.value;
      clearTimeout(tunda);
      tunda = setTimeout(terapkan, 60);
    });
  }
  if (pilihSistem) pilihSistem.addEventListener('change', function () { state.sistem = pilihSistem.value; terapkan(); });
  if (cekUbah) cekUbah.addEventListener('change', function () { state.berubah = cekUbah.checked; terapkan(); });
  radios.forEach(function (r) {
    r.addEventListener('change', function () {
      if (!r.checked) return;
      state.versi = r.value;
      sinkronUI();
      terapkan();
    });
  });
  anak.forEach(function (b) {
    b.addEventListener('click', function () {
      var l = b.dataset.level;
      if (state.level.has(l)) state.level.delete(l); else state.level.add(l);
      sinkronUI();
      terapkan();
    });
  });
  tombolReset.forEach(function (t) {
    t.addEventListener('click', function () {
      state.q = '';
      state.sistem = '';
      state.berubah = false;
      state.level.clear();
      sinkronUI();
      terapkan();
      if (kotak) kotak.focus();
    });
  });

  sinkronUI();
  terapkan();
})();
