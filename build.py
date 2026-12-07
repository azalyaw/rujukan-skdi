#!/usr/bin/env python3
"""
Pembuat situs Rujukan SKDI.

Membaca file .md di folder penyakit/ dan halaman/, lalu menulis situs statis
ke folder dist/.

Cara pakai:
    python build.py           # hasil di dist/
    python build.py --draf    # ikut sertakan halaman berstatus "draf"

Dibutuhkan: Python 3.9+ dan paket di requirements.txt (markdown, pyyaml).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

import markdown
import yaml

ROOT = Path(__file__).resolve().parent
SRC_PENYAKIT = ROOT / "penyakit"
SRC_HALAMAN = ROOT / "halaman"
SRC_STATIC = ROOT / "static"
OUT = ROOT / "dist"

LEVELS = ["1", "2", "3A", "3B", "4A"]
LEVEL_ARTI = {
    "1": "Mengenali dan menjelaskan",
    "2": "Mendiagnosis dan merujuk",
    "3A": "Mendiagnosis, penatalaksanaan awal, dan merujuk (bukan gawat darurat)",
    "3B": "Mendiagnosis, penatalaksanaan awal, dan merujuk (gawat darurat)",
    "4A": "Mendiagnosis dan penatalaksanaan mandiri dan tuntas",
}
VERSI = [
    {"kode": "2012", "nama": "SKDI 2012", "kunci": "skdi2012"},
    {"kode": "2019", "nama": "SNPPDI 2019", "kunci": "snppdi2019"},
    {"kode": "2026", "nama": "SKDI 2026", "kunci": "skdi2026"},
]
BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
TINGGI_ANAK = [4.5, 6.5, 8.5, 10.5, 12.5]  # rem, tinggi tangga di beranda


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------

def esc(s) -> str:
    return html.escape(str(s), quote=True)


def norm(s) -> str:
    """Huruf kecil, tanpa aksen, spasi rapi. Dipakai untuk pencarian."""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s.lower()).strip()


def jadikan_slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def teks_polos(h: str) -> str:
    t = re.sub(r"<[^>]+>", " ", h)
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def tanggal(v):
    """Kembalikan (objek date atau None, teks tanggal Indonesia)."""
    if isinstance(v, dt.datetime):
        v = v.date()
    if isinstance(v, str) and v.strip():
        try:
            v = dt.date.fromisoformat(v.strip())
        except ValueError:
            return None, v.strip()
    if isinstance(v, dt.date):
        return v, f"{v.day} {BULAN[v.month - 1]} {v.year}"
    return None, ""


def level_bersih(v) -> str:
    return "" if v is None else str(v).strip().upper()


def baca_md(path: Path):
    teks = path.read_text(encoding="utf-8-sig")
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n(.*))?$", teks, re.DOTALL)
    if not m:
        raise ValueError("file harus diawali blok data di antara dua baris ---")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("blok data di awal file tidak terbaca sebagai daftar isian")
    return meta, (m.group(2) or "")


def render_md(teks: str):
    md = markdown.Markdown(
        extensions=["toc", "tables", "admonition", "attr_list", "sane_lists", "footnotes", "md_in_html"],
        extension_configs={"toc": {"toc_depth": "2-3"}},
    )
    isi = md.convert(teks)
    isi = isi.replace("<table>", '<div class="tabel"><table>').replace("</table>", "</table></div>")
    toc = [t for t in md.toc_tokens if t.get("level") == 2]
    return isi, toc


# --------------------------------------------------------------------------
# Konfigurasi
# --------------------------------------------------------------------------

def konfigurasi() -> dict:
    cfg = {
        "nama": "Rujukan SKDI",
        "slogan": "",
        "deskripsi": "",
        "pemilik": "",
        "domain": "",
        "base_path": "",
        "email_koreksi": "",
        "versi_default": "2026",
    }
    f = ROOT / "situs.yml"
    if f.exists():
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        cfg.update({k: v for k, v in data.items() if v is not None})
    cfg["versi_default"] = str(cfg["versi_default"])
    if cfg["versi_default"] not in [v["kode"] for v in VERSI]:
        cfg["versi_default"] = "2026"
    bp = str(cfg["base_path"]).strip().strip("/")
    cfg["base_path"] = f"/{bp}" if bp else ""
    dom = str(cfg["domain"]).strip().replace("https://", "").replace("http://", "").strip("/")
    cfg["domain"] = dom
    cfg["base_url"] = f"https://{dom}" if dom else ""
    return cfg


# --------------------------------------------------------------------------
# Membaca halaman penyakit
# --------------------------------------------------------------------------

DRAF = object()


def muat_penyakit(path: Path, galat: list, peringatan: list, sertakan_draf: bool):
    nm = path.name
    try:
        meta, badan = baca_md(path)
    except Exception as e:  # noqa: BLE001
        galat.append(f"{nm}: {e}")
        return None

    status = str(meta.get("status") or "terbit").strip().lower()
    if status not in ("terbit", "draf", "contoh"):
        peringatan.append(f"{nm}: status '{status}' tidak dikenal, dianggap 'terbit'")
        status = "terbit"
    if status == "draf" and not sertakan_draf:
        return DRAF

    judul = str(meta.get("judul") or "").strip()
    if not judul:
        galat.append(f"{nm}: isian 'judul' kosong")
        return None

    alias = meta.get("alias") or []
    if isinstance(alias, str):
        alias = [a.strip() for a in alias.split(",")]
    alias = [str(a).strip() for a in alias if str(a).strip()]

    lv = {}
    for v in VERSI:
        nilai = level_bersih(meta.get(v["kunci"]))
        if nilai and nilai not in LEVELS:
            galat.append(f"{nm}: level '{nilai}' pada {v['kunci']} tidak dikenal (pakai 1, 2, 3A, 3B, atau 4A)")
            nilai = ""
        lv[v["kode"]] = nilai
    if not any(lv.values()):
        peringatan.append(f"{nm}: belum ada level kompetensi yang diisi")

    sistem = str(meta.get("sistem") or "").strip()
    if not sistem:
        peringatan.append(f"{nm}: isian 'sistem' kosong, dimasukkan ke 'Lainnya'")
        sistem = "Lainnya"
    icd10 = str(meta.get("icd10") or "").strip()
    if not icd10:
        peringatan.append(f"{nm}: isian 'icd10' kosong")

    tgl, tgl_teks = tanggal(meta.get("diperbarui"))
    if not tgl_teks:
        peringatan.append(f"{nm}: isian 'diperbarui' kosong")

    refs = []
    for r in meta.get("referensi") or []:
        if not isinstance(r, dict) or not str(r.get("judul") or "").strip():
            continue
        tautan = str(r.get("tautan") or "").strip()
        if tautan and not tautan.lower().startswith(("http://", "https://")):
            peringatan.append(f"{nm}: tautan referensi harus diawali http:// atau https:// ({tautan})")
            tautan = ""
        refs.append({
            "judul": str(r["judul"]).strip(),
            "penerbit": str(r.get("penerbit") or "").strip(),
            "tahun": str(r.get("tahun") or "").strip(),
            "tautan": tautan,
        })
    if not refs and status != "contoh":
        peringatan.append(f"{nm}: belum ada referensi")

    isi_html, toc = render_md(badan)
    return {
        "slug": jadikan_slug(path.stem),
        "judul": judul,
        "alias": alias,
        "icd10": icd10,
        "sistem": sistem,
        "lv": lv,
        "catatan_level": str(meta.get("catatan_level") or "").strip(),
        "tgl": tgl,
        "tgl_teks": tgl_teks,
        "status": status,
        "refs": refs,
        "isi": isi_html,
        "toc": toc,
        "teks": teks_polos(isi_html)[:6000],
    }


# --------------------------------------------------------------------------
# Potongan HTML
# --------------------------------------------------------------------------

def ubah(sebelum: str, sekarang: str):
    """Bandingkan level dua versi berurutan. Kembalikan (jenis, teks) atau None."""
    if not sebelum and not sekarang:
        return None
    if not sebelum:
        return ("baru", "Baru tercantum")
    if not sekarang:
        return ("hilang", "Tidak lagi tercantum")
    a, b = LEVELS.index(sebelum), LEVELS.index(sekarang)
    if a == b:
        return ("sama", "Tidak berubah")
    return ("naik" if b > a else "turun", f"{'Naik' if b > a else 'Turun'} dari {sebelum}")


def berubah(sebelum: str, sekarang: str) -> bool:
    u = ubah(sebelum, sekarang)
    return bool(u and u[0] != "sama")


def tangga(level: str, besar: bool = False) -> str:
    n = LEVELS.index(level) + 1 if level in LEVELS else 0
    batang = "".join('<i class="on"></i>' if k < n else "<i></i>" for k in range(5))
    arti = f"Level {level}" if level else "Tidak tercantum"
    kelas = "tangga tangga-besar" if besar else "tangga"
    return f'<span class="{kelas}" role="img" aria-label="{esc(arti)}">{batang}</span>'


def penanda(ub) -> str:
    if not ub or ub[0] == "sama":
        return ""
    return f'<span class="ubah ubah-{ub[0]}" title="{esc(ub[1])}"></span><span class="sr">{esc(ub[1])}</span>'


def logo_svg() -> str:
    batang = "".join(
        f'<rect x="{1.5 + i * 4.5}" y="{21 - (5 + i * 3)}" width="3.4" height="{5 + i * 3}" rx=".7"/>'
        for i in range(5)
    )
    return f'<svg class="logo" viewBox="0 0 24 22" aria-hidden="true">{batang}</svg>'


def layout(cfg, *, judul, deskripsi, isi, path, beranda=False, noindex=False) -> str:
    base = cfg["base_path"]
    nama = cfg["nama"]
    if beranda:
        judul_tab = f'{nama}: {cfg["slogan"]}' if cfg["slogan"] else nama
    else:
        judul_tab = f"{judul} | {nama}"
    kanonik = f'<link rel="canonical" href="{esc(cfg["base_url"] + path)}">' if cfg["base_url"] else ""
    robot = '<meta name="robots" content="noindex">' if noindex else ""
    cari_kecil = "" if beranda else (
        f'<form class="cari-kecil" action="{base}/" method="get" role="search">'
        '<label class="sr" for="cari-kecil">Cari penyakit</label>'
        '<input id="cari-kecil" type="search" name="q" placeholder="Cari penyakit" autocomplete="off">'
        "</form>"
    )
    if cfg["email_koreksi"]:
        koreksi = f'Menemukan kesalahan? <a href="mailto:{esc(cfg["email_koreksi"])}">Kirim koreksi</a>.'
    else:
        koreksi = f'Menemukan kesalahan? <a href="{base}/tentang/#koreksi">Lihat cara melapor</a>.'
    tahun = dt.date.today().year
    pemilik = f" {esc(cfg['pemilik'])}" if cfg["pemilik"] else ""
    v = cfg["aset_v"]
    return f"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(judul_tab)}</title>
<meta name="description" content="{esc(deskripsi)}">
{robot}{kanonik}
<meta property="og:type" content="website">
<meta property="og:locale" content="id_ID">
<meta property="og:site_name" content="{esc(nama)}">
<meta property="og:title" content="{esc(judul_tab)}">
<meta property="og:description" content="{esc(deskripsi)}">
<link rel="icon" type="image/svg+xml" href="{base}/aset/favicon.svg">
<script>try{{var t=localStorage.getItem('tema');if(t)document.documentElement.setAttribute('data-tema',t)}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..900&family=Literata:ital,opsz,wght@0,7..72,400..700;1,7..72,400..700&display=swap">
<link rel="stylesheet" href="{base}/aset/gaya.css?v={v}">
</head>
<body data-base="{base}">
<header class="kepala">
  <div class="wadah kepala-isi">
    <a class="merek" href="{base}/">{logo_svg()}<span>{esc(nama)}</span></a>
    <div class="nav">
      {cari_kecil}
      <a href="{base}/tentang/">Tentang</a>
      <button type="button" class="tema" data-tema-tombol aria-label="Ganti tema terang atau gelap">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>
      </button>
    </div>
  </div>
</header>
<main id="isi">
{isi}
</main>
<footer class="kaki">
  <div class="wadah kaki-isi">
    <p>Rujukan ini ditujukan bagi tenaga medis. Isinya tidak menggantikan penilaian klinis maupun dokumen pedoman aslinya.</p>
    <p>{koreksi} &copy; {tahun}{pemilik}</p>
  </div>
</footer>
<script src="{base}/aset/app.js?v={v}" defer></script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Halaman
# --------------------------------------------------------------------------

def baris_html(cfg, p) -> str:
    base = cfg["base_path"]
    c19 = berubah(p["lv"]["2012"], p["lv"]["2019"])
    c26 = berubah(p["lv"]["2019"], p["lv"]["2026"])
    sel = []
    for i, v in enumerate(VERSI):
        cur = p["lv"][v["kode"]]
        pen = ""
        if i > 0:
            pen = penanda(ubah(p["lv"][VERSI[i - 1]["kode"]], cur))
        label = cur or "&ndash;"
        sel.append(
            f'<span class="b-lv" data-v="{v["kode"]}"><span class="b-ver">{v["kode"]}</span>'
            f'{tangga(cur)}<span class="lv">{label}</span>{pen}</span>'
        )
    alias = f'<span class="b-alias">{esc(", ".join(p["alias"]))}</span>' if p["alias"] else ""
    tag = '<span class="tag-contoh">contoh</span>' if p["status"] == "contoh" else ""
    nt = norm(p["judul"])
    na = norm(" ".join(p["alias"] + [p["icd10"]]))
    return (
        f'<li class="baris" data-id="{esc(p["slug"])}" data-sistem="{esc(p["sistem"])}" '
        f'data-l12="{p["lv"]["2012"]}" data-l19="{p["lv"]["2019"]}" data-l26="{p["lv"]["2026"]}" '
        f'data-c19="{int(c19)}" data-c26="{int(c26)}" data-nt="{esc(nt)}" data-na="{esc(na)}">'
        f'<a class="baris-isi" href="{base}/penyakit/{p["slug"]}/">'
        f'<span class="b-nama"><strong>{esc(p["judul"])}{tag}</strong>{alias}</span>'
        f'<span class="b-icd">{esc(p["icd10"]) or "&ndash;"}</span>'
        f'<span class="b-sistem">{esc(p["sistem"])}</span>'
        f'{"".join(sel)}</a></li>'
    )


def halaman_beranda(cfg, daftar) -> str:
    vd = cfg["versi_default"]
    sistem_list = sorted({p["sistem"] for p in daftar}, key=norm)
    hitung = {lv: 0 for lv in LEVELS}
    for p in daftar:
        if p["lv"][vd] in hitung:
            hitung[p["lv"][vd]] += 1
    anak = "".join(
        f'<button type="button" class="anak" data-level="{lv}" aria-pressed="false" '
        f'aria-label="Level {lv}: {esc(LEVEL_ARTI[lv])}" title="{esc(LEVEL_ARTI[lv])}" '
        f'style="--h:{TINGGI_ANAK[i]}rem;--i:{i}">'
        f'<span class="anak-n">{hitung[lv]}</span><span class="anak-bar"></span>'
        f'<span class="anak-l">{lv}</span></button>'
        for i, lv in enumerate(LEVELS)
    )
    radios = "".join(
        f'<label class="seg"><input type="radio" name="versi" value="{v["kode"]}"'
        f'{" checked" if v["kode"] == vd else ""}><span>{esc(v["nama"])}</span></label>'
        for v in VERSI
    )
    opsi = "".join(f'<option value="{esc(s)}">{esc(s)}</option>' for s in sistem_list)
    arti = "".join(
        f'<div class="arti-baris">{tangga(lv)}<dt>{lv}</dt><dd>{esc(LEVEL_ARTI[lv])}</dd></div>' for lv in LEVELS
    )
    kepala_kolom = "".join(f'<span class="kolom-lv" data-v="{v["kode"]}">{v["kode"]}</span>' for v in VERSI)
    if daftar:
        baris = "".join(baris_html(cfg, p) for p in daftar)
        konten_daftar = f'<ul class="indeks" data-indeks>{baris}</ul>'
    else:
        konten_daftar = (
            '<p class="kosong-awal">Belum ada penyakit. Tambahkan file .md di folder <code>penyakit</code>, '
            "lalu jalankan build.</p>"
        )
    n = len(daftar)
    return f"""
<section class="hero">
  <div class="wadah hero-grid">
    <div class="hero-teks">
      <h1>Cari penyakit, lihat levelnya di tiga versi SKDI</h1>
      <p class="hero-ket">Tiap halaman memuat level kompetensi di SKDI 2012, SNPPDI 2019, dan SKDI 2026, lalu ringkasan tata laksana dari pedoman klinis terbaru.</p>
      <div class="cari">
        <label class="sr" for="cari">Cari penyakit</label>
        <input id="cari" type="search" placeholder="Penyakit, gejala, atau ICD-10" autocomplete="off" enterkeyhint="search">
        <kbd class="pintas" aria-hidden="true">/</kbd>
      </div>
    </div>
    <div class="anak-wrap" role="group" aria-labelledby="anak-ket">
      <p class="anak-ket" id="anak-ket">Pilih level untuk menyaring daftar</p>
      <div class="anak-set">{anak}</div>
    </div>
  </div>
</section>
<section class="daftar" data-daftar data-versi="{vd}">
  <div class="wadah">
    <div class="kontrol">
      <div class="versi-grup" role="radiogroup" aria-label="Level menurut versi">
        <span class="kontrol-label" aria-hidden="true">Level menurut</span>
        <div class="versi">{radios}</div>
      </div>
      <label class="pilih"><span class="sr">Sistem organ</span>
        <select id="sistem"><option value="">Semua sistem organ</option>{opsi}</select>
      </label>
      <label class="cek"><input type="checkbox" id="berubah"><span>Hanya yang berubah dari versi sebelumnya</span></label>
      <button type="button" class="tombol tombol-kecil" data-reset hidden>Atur ulang</button>
      <p class="hitung" data-hitung aria-live="polite">Menampilkan {n} dari {n} penyakit</p>
    </div>
    <details class="arti">
      <summary>Arti level kompetensi</summary>
      <dl class="arti-daftar">{arti}</dl>
    </details>
    <div class="indeks-kepala" aria-hidden="true">
      <span>Penyakit</span><span>ICD-10</span><span>Sistem organ</span>{kepala_kolom}
    </div>
    {konten_daftar}
    <div class="kosong" data-kosong hidden>
      <p>Tidak ada penyakit yang cocok dengan pencarian dan filter ini.</p>
      <button type="button" class="tombol" data-reset>Atur ulang filter</button>
    </div>
  </div>
</section>
"""


def halaman_penyakit(cfg, p) -> str:
    base = cfg["base_path"]
    banner = ""
    if p["status"] == "contoh":
        banner = (
            '<p class="contoh" role="note"><strong>Halaman contoh.</strong> Level kompetensi dan isi klinis di sini '
            "hanya ilustrasi tampilan dan belum diverifikasi. Ganti atau hapus sebelum situs dipublikasikan.</p>"
        )
    alias = f'<p class="p-alias">Juga dikenal sebagai {esc(", ".join(p["alias"]))}</p>' if p["alias"] else ""

    meta = []
    if p["icd10"]:
        meta.append(("ICD-10", esc(p["icd10"])))
    meta.append(("Sistem organ", f'<a href="{base}/?sistem={quote(p["sistem"])}">{esc(p["sistem"])}</a>'))
    meta.append(("Terakhir ditinjau", esc(p["tgl_teks"]) if p["tgl_teks"] else "Belum diisi"))
    meta_html = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in meta)

    kolom = []
    for i, v in enumerate(VERSI):
        cur = p["lv"][v["kode"]]
        kelas = ""
        mark = ""
        if i == 0:
            catatan = "Acuan awal" if cur else "Tidak tercantum"
        else:
            prev_v = VERSI[i - 1]
            ub = ubah(p["lv"][prev_v["kode"]], cur)
            if not ub:
                catatan = "Tidak tercantum"
            elif ub[0] == "sama":
                catatan = f"Tidak berubah dari {prev_v['nama']}"
            else:
                catatan = ub[1]
                kelas = " lv-berubah"
                mark = f'<span class="ubah ubah-{ub[0]}" aria-hidden="true"></span>'
        kolom.append(
            f'<div class="lv-kolom{kelas}"><h3 class="lv-versi">{esc(v["nama"])}</h3>'
            f'<div class="lv-baris">{tangga(cur, besar=True)}<p class="lv-angka">{cur or "&ndash;"}</p></div>'
            f'<p class="lv-arti">{esc(LEVEL_ARTI[cur]) if cur else "Tidak tercantum dalam versi ini"}</p>'
            f'<p class="lv-ubah">{mark}<span>{esc(catatan)}</span></p></div>'
        )
    catatan_level = f'<p class="p-catatan-level">{esc(p["catatan_level"])}</p>' if p["catatan_level"] else ""

    refs_html = ""
    if p["refs"]:
        item = []
        for r in p["refs"]:
            jd = esc(r["judul"])
            if r["tautan"]:
                jd = f'<a href="{esc(r["tautan"])}" rel="noopener">{jd}</a>'
            info = ", ".join(x for x in (r["penerbit"], r["tahun"]) if x)
            info_html = f'<span class="r-info">{esc(info)}</span>' if info else ""
            item.append(f"<li>{jd}{info_html}</li>")
        refs_html = f'<section class="referensi" id="referensi"><h2>Referensi</h2><ol>{"".join(item)}</ol></section>'

    toc_item = [
        f'<li><a href="#{esc(t["id"])}">{esc(html.unescape(t["name"]))}</a></li>' for t in p["toc"]
    ]
    if refs_html:
        toc_item.append('<li><a href="#referensi">Referensi</a></li>')
    toc = (
        '<nav class="p-toc" aria-label="Di halaman ini"><p class="p-toc-judul">Di halaman ini</p>'
        f'<ul>{"".join(toc_item)}</ul></nav>'
        if toc_item else ""
    )

    return f"""
<article class="penyakit wadah">
  <nav class="remah" aria-label="Jalur halaman"><a href="{base}/">Beranda</a> / <a href="{base}/?sistem={quote(p["sistem"])}">{esc(p["sistem"])}</a></nav>
  {banner}
  <header class="p-kepala">
    <h1 class="p-judul">{esc(p["judul"])}</h1>
    {alias}
    <dl class="p-meta">{meta_html}</dl>
  </header>
  <section class="lv-panel-wrap" aria-labelledby="h-level">
    <h2 class="sr" id="h-level">Level kompetensi</h2>
    <div class="lv-panel">{"".join(kolom)}</div>
    {catatan_level}
  </section>
  <div class="p-tata">
    <div class="prose">{p["isi"]}{refs_html}</div>
    {toc}
  </div>
</article>
"""


def halaman_umum(judul, isi_html) -> str:
    return f'<article class="halaman wadah"><h1 class="p-judul">{esc(judul)}</h1><div class="prose">{isi_html}</div></article>'


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def tulis(path: Path, teks: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(teks, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Bangun situs Rujukan SKDI ke folder dist/")
    ap.add_argument("--draf", action="store_true", help="sertakan halaman berstatus draf")
    args = ap.parse_args()

    cfg = konfigurasi()
    galat: list[str] = []
    peringatan: list[str] = []

    # Aset statis
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    if SRC_STATIC.exists():
        shutil.copytree(SRC_STATIC, OUT / "aset")
    h = hashlib.sha1()
    for nama in ("gaya.css", "app.js"):
        f = SRC_STATIC / nama
        if f.exists():
            h.update(f.read_bytes())
    cfg["aset_v"] = h.hexdigest()[:8]

    # Penyakit
    daftar = []
    dilewati = 0
    slug_terpakai: dict[str, str] = {}
    for f in sorted(SRC_PENYAKIT.glob("*.md")):
        p = muat_penyakit(f, galat, peringatan, args.draf)
        if p is DRAF:
            dilewati += 1
            continue
        if p is None:
            continue
        if p["slug"] in slug_terpakai:
            galat.append(f"{f.name}: nama file sama dengan {slug_terpakai[p['slug']]} setelah dijadikan alamat web")
            continue
        slug_terpakai[p["slug"]] = f.name
        daftar.append(p)
    daftar.sort(key=lambda p: norm(p["judul"]))

    # Beranda
    deskripsi_beranda = cfg["deskripsi"] or (
        "Level kompetensi penyakit di SKDI 2012, SNPPDI 2019, dan SKDI 2026, "
        "disertai ringkasan tata laksana dari pedoman klinis terbaru."
    )
    tulis(OUT / "index.html", layout(
        cfg, judul=cfg["nama"], deskripsi=deskripsi_beranda,
        isi=halaman_beranda(cfg, daftar), path="/", beranda=True,
    ))

    # Penyakit
    for p in daftar:
        desk = (
            f"Level kompetensi {p['judul']} di SKDI 2012, SNPPDI 2019, dan SKDI 2026, "
            "serta ringkasan tata laksana dari pedoman klinis."
        )
        tulis(OUT / "penyakit" / p["slug"] / "index.html", layout(
            cfg, judul=p["judul"], deskripsi=desk, isi=halaman_penyakit(cfg, p),
            path=f"/penyakit/{p['slug']}/", noindex=(p["status"] == "contoh"),
        ))

    # Halaman umum (tentang, dll.)
    if SRC_HALAMAN.exists():
        for f in sorted(SRC_HALAMAN.glob("*.md")):
            try:
                meta, badan = baca_md(f)
            except Exception as e:  # noqa: BLE001
                galat.append(f"{f.name}: {e}")
                continue
            judul = str(meta.get("judul") or f.stem).strip()
            isi_html, _ = render_md(badan)
            slug = jadikan_slug(f.stem)
            tulis(OUT / slug / "index.html", layout(
                cfg, judul=judul, deskripsi=str(meta.get("deskripsi") or deskripsi_beranda),
                isi=halaman_umum(judul, isi_html), path=f"/{slug}/",
            ))

    # 404
    tulis(OUT / "404.html", layout(
        cfg, judul="Halaman tidak ditemukan", deskripsi="Halaman tidak ditemukan.", path="/404.html", noindex=True,
        isi=(
            '<article class="halaman wadah"><h1 class="p-judul">Halaman tidak ditemukan</h1>'
            f'<div class="prose"><p>Alamat ini tidak ada atau sudah dipindahkan. '
            f'Cari penyakitnya dari <a href="{cfg["base_path"]}/">beranda</a>.</p></div></article>'
        ),
    ))

    # Indeks pencarian: id -> teks isi yang sudah dinormalisasi
    tulis(OUT / "indeks-pencarian.json", json.dumps(
        {p["slug"]: norm(p["teks"]) for p in daftar}, ensure_ascii=False, separators=(",", ":"),
    ))

    # Berkas pendukung
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    if cfg["domain"]:
        (OUT / "CNAME").write_text(cfg["domain"] + "\n", encoding="utf-8")
    if cfg["base_url"]:
        urls = [("/", None)] + [(f"/penyakit/{p['slug']}/", p["tgl"]) for p in daftar if p["status"] != "contoh"]
        baris = []
        for path, tgl in urls:
            lm = f"<lastmod>{tgl.isoformat()}</lastmod>" if tgl else ""
            baris.append(f"<url><loc>{esc(cfg['base_url'] + path)}</loc>{lm}</url>")
        tulis(OUT / "sitemap.xml", (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(baris) + "</urlset>\n"
        ))
        tulis(OUT / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {cfg['base_url']}/sitemap.xml\n")

    # Ringkasan
    contoh = sum(1 for p in daftar if p["status"] == "contoh")
    print(f"Selesai: {len(daftar)} penyakit ditulis ke {OUT.relative_to(ROOT)}/")
    if dilewati:
        print(f"  {dilewati} halaman draf dilewati (pakai --draf untuk menyertakan)")
    if contoh:
        print(f"  {contoh} halaman berstatus 'contoh': hapus atau ganti sebelum dipublikasikan")
    for w in peringatan:
        print(f"  peringatan: {w}")
    for g in galat:
        print(f"  GALAT: {g}", file=sys.stderr)
    return 1 if galat else 0


if __name__ == "__main__":
    sys.exit(main())
