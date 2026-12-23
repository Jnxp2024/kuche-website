#!/usr/bin/env python3
"""Build the translated pages of kuche.ae from index.html.

index.html (English) is the only page edited by hand. This script writes
/ar/ /fa/ /ur/ /hi/ /ru/ /zh/ index.html, refreshes the hreflang block in
index.html, and writes sitemap.xml and robots.txt.

    python3 tools/build_i18n.py

Translations live in tools/i18n/<lang>.txt as "<number><TAB><text>", where the
number is the position of the English string in tools/keys.json. After changing
English text, update keys.json (tools/extract.py lists the page's strings) and
the matching lines; the build stops and names any string it cannot translate.
"""
import html, json, pathlib, re, sys, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://kuche.ae"
LANGS = {  # code: (dir, og:locale, templates)
    "ar": ("rtl", "ar_AE", ("{}: شاهد الصور والتفاصيل", "عبوة Küche {}", "شعار {}")),
    "fa": ("rtl", "fa_IR", ("{}: دیدن عکس‌ها و جزئیات", "بسته Küche {}", "لوگوی {}")),
    "ur": ("rtl", "ur_PK", ("{}: تصاویر اور تفصیل دیکھیں", "Küche {} پیک", "{} کا لوگو")),
    "hi": ("ltr", "hi_IN", ("{}: तस्वीरें और जानकारी देखें", "Küche {} पैक", "{} का लोगो")),
    "ru": ("ltr", "ru_RU", ("{}: фото и описание", "Упаковка Küche {}", "Логотип {}")),
    "zh": ("ltr", "zh_CN", ("{}：查看照片和详情", "Küche {} 包装", "{} 标志")),
}
KEEP = {"Küche", "EN", "English", "WhatsApp", "Instagram", "tili.ae", "@kuche.ae", "callus@kuche.ae",
        "sales@tili.ae", "TiLi Star Trading LLC", "Crunch of Joy", "Seed of Joy", "Carrefour", "Sharjah Coop",
        "GMG", "Grandiose", "Mark & Save", "Day to Day", "Amazon", "noon", "Careem", "Talabat",
        "TiLi Star Trading LLC · tili.ae"}
JS_UI = ["United Arab Emirates", "Pack size", "Made in", "Photo ", "Trade pack", "Flavours", "Flavour"]
TOKEN = re.compile(r"(<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->|<[^>]+>)", re.S)
CATALOG = re.compile(r'(<script id="catalog" type="application/json">)(.*?)(</script>)', re.S)
ALT_BLOCK = re.compile(r"<!--i18n:alternates-->.*?<!--/i18n:alternates-->", re.S)

def url(code): return f"{SITE}/" if code == "en" else f"{SITE}/{code}/"

def alternates():
    rows = [f'<link rel="alternate" hreflang="{c}" href="{url(c)}">' for c in ["en", *LANGS]]
    rows.append(f'<link rel="alternate" hreflang="x-default" href="{url("en")}">')
    return "<!--i18n:alternates-->" + "\n".join(rows) + "<!--/i18n:alternates-->"

def load(code, keys):
    table = {}
    for line in (ROOT / "tools/i18n" / f"{code}.txt").read_text(encoding="utf-8").splitlines():
        if line.strip():
            n, text = line.split("\t", 1)
            table[keys[int(n)]] = text
    missing = [k for k in keys if k not in table]
    if missing: sys.exit(f"{code}: no translation for {missing[:5]}")
    return table

class Translator:
    def __init__(self, code, table, names):
        self.code, self.t, self.names = code, table, names
        self.see, self.pack, self.logo = LANGS[code][2]
        self.unknown = set()

    def __call__(self, s):
        key = " ".join(s.split())
        if not key or not re.search(r"[A-Za-z]{2}", key) or key in KEEP or key in self.names: return s
        if key in self.t: return self.t[key]
        if s in self.t: return self.t[s]
        m = re.fullmatch(r"(.*): see photos and details", key)
        if m: return self.see.format(self.parts(m.group(1)))
        m = re.fullmatch(r"Küche (.*) pack", key)
        if m: return self.pack.format(m.group(1).strip())
        m = re.fullmatch(r"(.*) logo", key)
        if m: return self.logo.format(m.group(1))
        self.unknown.add(key)
        return s

    def parts(self, label):
        """'Pistachio Kunafa, Milk' -> product name kept as on the pack, flavour translated."""
        for name in sorted(self.names, key=len, reverse=True):
            if label == name: return name
            if label.startswith(name + ", "):
                rest = label[len(name) + 2:]
                return f"{name}, {self.t.get(rest, rest)}"
        return label

def build(code, src, keys):
    cat = json.loads(CATALOG.search(src).group(2))
    tr = Translator(code, load(code, keys), {c["name"] for c in cat})
    direction, locale, _ = LANGS[code]

    for c in cat:
        for f in ("line", "desc", "sizes", "trade"):
            if c.get(f): c[f] = tr(c[f])
        for v in c["variants"]:
            if v.get("name"): v["name"] = tr(v["name"])

    def attr(m):
        return f'{m.group(1)}="{html.escape(tr(html.unescape(m.group(2))), quote=True)}"'

    def tag(t):
        if t.startswith("<script"):
            if 'id="catalog"' in t:
                return CATALOG.sub(lambda m: m.group(1) + json.dumps(cat, ensure_ascii=False).replace("</", "<\\/") + m.group(3), t)
            if "application/ld+json" in t:
                return ld(t)
            for s in JS_UI:
                t = t.replace("'" + s + "'", json.dumps(tr(s), ensure_ascii=False))
            return t
        if t.startswith(("<style", "<!--")): return t
        if t.startswith("<html"): return f'<html lang="{code}" dir="{direction}">'
        if t.startswith("<meta") and re.search(r'(name="description"|property="og:(title|description)")', t):
            t = re.sub(r'(content)="([^"]*)"', attr, t)
        if 'rel="canonical"' in t: return f'<link rel="canonical" href="{url(code)}">'
        if 'property="og:url"' in t:
            return f'<meta property="og:url" content="{url(code)}">\n<meta property="og:locale" content="{locale}">'
        return re.sub(r'\b(alt|aria-label|title|placeholder)="([^"]*)"', attr, t)

    def ld(t):
        body = re.search(r">(.*)</script>", t, re.S).group(1)
        data = json.loads(body)
        if data.get("@type") == "FAQPage":
            data["inLanguage"] = code
            for q in data["mainEntity"]:
                q["name"], q["acceptedAnswer"]["text"] = tr(q["name"]), tr(q["acceptedAnswer"]["text"])
            return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"
        if data.get("@type") != "ItemList": return t
        data["name"] = tr("More Küche products")
        data["inLanguage"] = code
        for el, c in zip(data["itemListElement"], cat):
            el["item"]["category"], el["item"]["description"] = c["line"], c["desc"]
        return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"

    out = []
    for i, piece in enumerate(TOKEN.split(src)):
        if i % 2: out.append(tag(piece)); continue
        core = piece.strip()
        if not core: out.append(piece); continue
        lead, trail = piece[:len(piece) - len(piece.lstrip())], piece[len(piece.rstrip()):]
        out.append(lead + html.escape(tr(html.unescape(core)), quote=False) + trail)
    page = "".join(out)
    if tr.unknown: sys.exit(f"{code}: untranslated text on the page: {sorted(tr.unknown)[:8]}")

    # the page sits one folder down, so point assets at the site root
    page = re.sub(r'(["\'(])(img|video|fonts)/', r"\1/\2/", page)
    page = page.replace('href="#', 'href="#')
    out_dir = ROOT / code
    out_dir.mkdir(exist_ok=True)
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    return len(page)

def main():
    index = ROOT / "index.html"
    src = ALT_BLOCK.sub(alternates(), index.read_text(encoding="utf-8"))
    index.write_text(src, encoding="utf-8")
    keys = json.loads((ROOT / "tools/keys.json").read_text(encoding="utf-8"))
    for code in LANGS:
        print(code, build(code, src, keys), "bytes")

    today = datetime.date.today().isoformat()
    links = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{url(c)}"/>' for c in ["en", *LANGS])
    links += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{url("en")}"/>'
    urls = "".join(f"\n  <url>\n    <loc>{url(c)}</loc>\n    <lastmod>{today}</lastmod>{links}\n  </url>" for c in ["en", *LANGS])
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        f'xmlns:xhtml="http://www.w3.org/1999/xhtml">{urls}\n</urlset>\n', encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /tools/\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

if __name__ == "__main__":
    main()
