#!/usr/bin/env python3
"""Build one static, Google-indexable page per live listing (for-rent/<slug>.html) from the
Tenant Turner feed, using home.html as the template, and add them to sitemap.xml.
Runs in the Pages deploy workflow (on every push and every 3 hours). If the feed is down it
does nothing and the rest of the site still deploys."""
import html, json, os, re, sys, urllib.request

FEED = "https://app.tenantturner.com/listings-json/2342"
SITE = "https://rtmhouses.com"
ROOT = os.path.dirname(os.path.abspath(__file__))

def slug(l):
    s = re.sub(r"[^a-z0-9]+", "-", f"{l.get('address','')} {l.get('city','')}".lower()).strip("-")
    return f"{s}-{l['id']}"

def main():
    try:
        with urllib.request.urlopen(urllib.request.Request(FEED, headers={"User-Agent": "rtmhouses-build"}), timeout=30) as r:
            feed = json.load(r)
    except Exception as e:
        print("feed unavailable, skipping listing pages:", e); return
    tpl = open(os.path.join(ROOT, "home.html"), encoding="utf-8").read()
    out = os.path.join(ROOT, "for-rent"); os.makedirs(out, exist_ok=True)
    urls = []
    for l in feed if isinstance(feed, list) else []:
        if not l.get("id") or not l.get("address"): continue
        esc = lambda v: html.escape(str(v or ""), quote=True)
        addr, city, zipc = l["address"], l.get("city", ""), l.get("zip", "")
        rent = re.sub(r"[^0-9.]", "", str(l.get("rentAmount") or ""))
        beds, baths = l.get("beds") or "", (l.get("baths") or "").replace(".0", "")
        rent_txt = f"${int(float(rent)):,}/mo" if rent else ""
        bb = " ".join(x for x in [f"{beds} bed" if beds else "", f"{baths} bath" if baths else ""] if x)
        title = f"{addr}, {city} AL — {bb} house for rent {rent_txt} | Rising Tide Homes".replace("  ", " ")
        desc = f"{bb} house for rent at {addr}, {city}, AL {zipc}" + (f" for {rent_txt}" if rent_txt else "") + ". See photos, book a self-guided showing and apply online with Rising Tide Homes."
        url = f"{SITE}/for-rent/{slug(l)}.html"
        ld = {"@context": "https://schema.org", "@type": "SingleFamilyResidence", "name": addr, "url": url,
              "address": {"@type": "PostalAddress", "streetAddress": addr, "addressLocality": city, "addressRegion": "AL", "postalCode": zipc},
              "numberOfBedrooms": beds or None, "numberOfBathroomsTotal": baths or None, "image": l.get("photo") or None,
              "geo": {"@type": "GeoCoordinates", "latitude": l.get("latitude"), "longitude": l.get("longitude")} if l.get("latitude") else None}
        ld = {k: v for k, v in ld.items() if v}
        offer = {"@context": "https://schema.org", "@type": "Offer", "url": url, "priceCurrency": "USD", "price": rent or None,
                 "businessFunction": "http://purl.org/goodrelations/v1#LeaseOut", "seller": {"@type": "Organization", "name": "Rising Tide Homes", "url": SITE}}
        offer = {k: v for k, v in offer.items() if v}
        p = tpl
        p = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", p, count=1, flags=re.S)
        p = re.sub(r'(<meta name="description" content=")[^"]*', r"\g<1>" + esc(desc).replace("\\", "\\\\"), p, count=1)
        p = re.sub(r'(<meta property="og:description" content=")[^"]*', r"\g<1>" + esc(desc).replace("\\", "\\\\"), p, count=1)
        p = re.sub(r'(<meta property="og:title" content=")[^"]*', r"\g<1>" + esc(title).replace("\\", "\\\\"), p, count=1)
        p = p.replace(f'href="{SITE}/home.html"', f'href="{url}"').replace(f'content="{SITE}/home.html"', f'content="{url}"')
        if l.get("photo"): p = p.replace(f'content="{SITE}/assets/og.jpg"', f'content="{esc(l["photo"])}"')
        head_add = ('<base href="/">\n<script>window.RT_ID=' + json.dumps(str(l["id"])) + ';</script>\n'
                    '<script type="application/ld+json">' + json.dumps(ld) + '</script>\n'
                    '<script type="application/ld+json">' + json.dumps(offer) + '</script>\n')
        p = p.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + head_add, 1)
        # pre-fill the text Google reads before the script runs
        p = p.replace('<h1 id="h-addr">Loading…</h1><p id="h-city"></p>', f'<h1 id="h-addr">{esc(addr)}</h1><p id="h-city">{esc(city)}, AL {esc(zipc)}</p>', 1)
        p = p.replace('<span id="bc">House</span>', f'<span id="bc">{esc(addr)}</span>', 1)
        p = p.replace('<p class="desc" id="h-desc"></p>', f'<p class="desc" id="h-desc">{esc(l.get("description"))}</p>', 1)
        open(os.path.join(out, f"{slug(l)}.html"), "w", encoding="utf-8").write(p)
        urls.append(url)
    sm = os.path.join(ROOT, "sitemap.xml")
    s = open(sm, encoding="utf-8").read()
    s = s.replace("</urlset>", "".join(f"  <url><loc>{u}</loc><changefreq>daily</changefreq></url>\n" for u in urls) + "</urlset>")
    open(sm, "w", encoding="utf-8").write(s)
    print(f"wrote {len(urls)} listing pages")

if __name__ == "__main__":
    main()
