"""Builds the whole site from products.json and the templates in src/.

Run:  python3 build.py
Edit products.json to add, remove or change picks, then run this again.

Writes:
  index.html                 home page with the grid
  guides/<slug>/index.html   one page per guide in guides.json
  collections/<slug>/index.html  one page per list in collections.json
  picks/<slug>/index.html    one page per pick (plus a redirect for each "old_slugs" entry)
  404.html                   shown by GitHub Pages for any address that doesn't exist
  sitemap.xml, robots.txt

Each pick's "why" is a list of paragraphs in your own words. A pick with no
"why" yet still gets a page, but it is marked noindex and left out of the
sitemap until you write it, so Google never sees a page with no text on it.

There are no prices on purpose. Amazon only lets affiliates show prices that come
from its own API, so do not type them in by hand.

Optional per pick: "old_slugs" (list of past slugs to redirect here), "button"
(replaces the "View at <store>" text) and "story" (a list of paragraphs on the
history of the product, shown under the buy button as "The story").

share/<slug>.jpg is the picture shown when a link is shared. After adding a pick or
guide, or changing a name or photo, run: node tools/share.js

Guides live in guides.json. Each one lists picks by slug with its own text, so a
guide always uses the same photo and store link as the pick page. The build stops
if a guide names a slug that isn't on the site.

Collections live in collections.json. Each one is the page for a tag or category
("filter"), split into groups. A pick that has the tag but isn't in a group yet is
still shown, under "Also on this list", and the build prints a reminder.

Home page rows are set at the top of products.json: "home_stories" (pick plus a one
line hook taken from its story) and "newest" (put a new pick's slug first; the first
four are used).
"""
import datetime, html, json, os, re, shutil

SITE = "https://worthowning.net/"

data = json.load(open("products.json", encoding="utf-8"))
CSS = open("src/style.css", encoding="utf-8").read()
HOME = open("src/page.html", encoding="utf-8").read()
PRODUCT = open("src/product.html", encoding="utf-8").read()
GUIDE = open("src/guide.html", encoding="utf-8").read()
COLLECTION = open("src/collection.html", encoding="utf-8").read()
NOT_FOUND = open("src/404.html", encoding="utf-8").read()
guides = json.load(open("guides.json", encoding="utf-8"))["guides"]
collections = json.load(open("collections.json", encoding="utf-8"))["collections"]
TAG = data.get("amazon_tag", "")
cats = {c["id"]: c["label"] for c in data["categories"]}
tags = {t["id"]: t["label"] for t in data["tags"]}
e = html.escape


# ---------- helpers ----------

def is_amazon(url):
    return re.match(r"^https://(www\.)?amazon\.com/", url or "") is not None

def store_link(p):
    """Returns (url, rel) for the outbound store link."""
    url = p.get("url") or ""
    paid = bool(p.get("affiliate"))
    if TAG and is_amazon(url):
        url += ("&" if "?" in url else "?") + "tag=" + TAG
        paid = True
    return url, ("sponsored nofollow noopener" if paid else "noopener"), paid

def name_html(text):
    # Keeps model numbers such as G-1205 from splitting across lines.
    out = []
    for w in text.split(" "):
        out.append('<span class="nb">%s</span>' % e(w) if "-" in w else e(w))
    return " ".join(out)

def image_size(path):
    # Reads width and height from a WebP header so the browser can reserve space.
    try:
        b = open(path, "rb").read(30)
        if b[12:16] == b"VP8X":
            return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        if b[12:16] == b"VP8 ":
            return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
        if b[12:16] == b"VP8L":
            v = int.from_bytes(b[21:25], "little")
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
    except OSError:
        pass
    return 0, 0

def img_tag(p, lazy=False, priority=False):
    w, h = image_size(p["image"])
    return '<img src="/%s" alt="%s"%s%s%s decoding="async">' % (
        e(p["image"]), e(p["brand"] + " " + p["name"]),
        ' width="%d" height="%d"' % (w, h) if w else "",
        ' loading="lazy"' if lazy else "",
        ' fetchpriority="high"' if priority else "")

def art(p, extra="", lazy=False, priority=False):
    if p.get("image"):
        return '<div class="art photo%s" aria-hidden="true">%s</div>' % (extra, img_tag(p, lazy, priority))
    return '<div class="art%s" aria-hidden="true"><span class="tile-mono">%s</span></div>' % (extra, e(p["brand"][0]))

def page_url(p):
    return "/picks/%s/" % p["slug"]

def has_copy(p):
    return any((s or "").strip() for s in p.get("why", []))

def guide_url(g):
    return "/guides/%s/" % g["slug"]

def collection_url(c):
    return "/collections/%s/" % c["slug"]

def filter_url(f):
    """The page for a tag or category if it has one, otherwise the filtered home page."""
    for c in collections:
        if c["filter"] == f:
            return collection_url(c)
    return "/#" + f

def buy_button(p, bid=""):
    # data-pick and data-spot are what analytics() reports when the button is clicked.
    url, rel, paid = store_link(p)
    return ('<a class="btn"%s data-pick="%s" data-spot="%s" href="%s" rel="%s">%s'
            '<svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M2 8 8 2M3.2 2H8v4.8" '
            'fill="none" stroke="currentColor" stroke-width="1.2"/></svg></a>') % (
        ' id="%s"' % bid if bid else "", e(p["slug"]),
        {"buy": "pick page", "buy-bar": "phone bar"}.get(bid, "guide"), e(url), rel, e(p.get("button") or "View at " + p["store"]))

def share_image(slug):
    """The picture shown when the page is shared, made by tools/share.js."""
    path = "share/%s.jpg" % slug
    if os.path.exists(path):
        return SITE + path
    print("No share image for %s. Run: node tools/share.js %s" % (slug, slug))
    return SITE + "share/home.jpg"

def json_ld(obj):
    return '<script type="application/ld+json">%s</script>' % (
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))

def analytics():
    ga = data.get("ga_id", "")
    if not ga:
        return ""
    return ('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n'
            '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}'
            'gtag("js",new Date());gtag("config","%s");'
            # Store clicks, by product. content_id and content_type are fields GA4 already reports on.
            '["click","auxclick"].forEach(function(t){document.addEventListener(t,function(v){'
            'var a=v.button<2&&v.target.closest&&v.target.closest("a[data-pick]");'
            'if(a)gtag("event","store_click",{content_id:a.dataset.pick,content_type:a.dataset.spot,transport_type:"beacon"})})});'
            '</script>\n') % (ga, ga)

def card(p, lazy):
    meta = e(p["brand"]) + (" · " + e(cats[p["cat"]]) if p.get("cat") else "")
    return ('<a class="card" href="%s">%s<div class="info"><p class="meta">%s</p>'
            '<h3 class="name">%s</h3></div>%s</a>') % (
        page_url(p), art(p, lazy=lazy), meta, name_html(p["name"]),
        '<span class="has-story">Story</span>' if p.get("story") else "")


# ---------- checks ----------

products = data["products"]
seen = set()
for p in products:
    if not p.get("slug"):
        raise SystemExit("Missing slug for %s %s" % (p["brand"], p["name"]))
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p["slug"]):
        raise SystemExit("Bad slug %r: use lowercase letters, numbers and hyphens" % p["slug"])
    if p["slug"] in seen:
        raise SystemExit("Duplicate slug %r" % p["slug"])
    seen.add(p["slug"])
for p in products:
    for old in p.get("old_slugs", []):
        if old in seen or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", old):
            raise SystemExit("Bad or reused old slug %r" % old)
        seen.add(old)
live = [p for p in products if not p.get("pending")]
by_slug = {p["slug"]: p for p in live}
for g in guides:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", g["slug"]):
        raise SystemExit("Bad guide slug %r" % g["slug"])
    listed = [it["slug"] for it in g["items"]]
    for s in listed + [r["slug"] for r in g["table"]["rows"]]:
        if s not in by_slug or s not in listed:
            raise SystemExit("Guide %r names %r, which isn't a live pick in that guide" % (g["slug"], s))

def in_filter(p, f):
    return p.get("cat") == f or f in p.get("tags", [])
for c in collections:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", c["slug"]) or not (c["filter"] in cats or c["filter"] in tags):
        raise SystemExit("Bad slug or filter in collection %r" % c["slug"])
    grouped = [s for gr in c["groups"] for s in gr["picks"]]
    for s in grouped:
        if s not in by_slug or not in_filter(by_slug[s], c["filter"]) or grouped.count(s) > 1:
            raise SystemExit("Collection %r: %r isn't a live pick with that tag, or is listed twice" % (c["slug"], s))
    for s in c["guides"]:
        if s not in [g["slug"] for g in guides]:
            raise SystemExit("Collection %r names unknown guide %r" % (c["slug"], s))
for s in [h["slug"] for h in data["home_stories"]] + data["newest"]:
    if s not in by_slug:
        raise SystemExit("The home page rows name %r, which isn't a live pick" % s)
for h in data["home_stories"]:
    if not by_slug[h["slug"]].get("story"):
        raise SystemExit("%r is in home_stories but has no story" % h["slug"])

def guide_list(gs, heading, hid, cls="guides"):
    return ('<section class="%s" id="%s" aria-labelledby="%s-h"><h2 id="%s-h">%s</h2><ul>%s</ul></section>') % (
        cls, hid, hid, hid, e(heading), "".join(
            '<li><a href="%s"><span class="g-title">%s</span><span class="g-text">%s</span></a></li>' % (
                guide_url(g), e(g["h1"]), e(g["card"])) for g in gs))


# ---------- home page ----------

def tab(fid, label, on=False):
    return '<button class="tab" type="button" data-filter="%s" aria-pressed="%s">%s</button>' % (
        fid, "true" if on else "false", e(label))

tabs = [tab("all", "All", True), tab("story", "Stories")]
tabs += [tab(t["id"], t["label"]) for t in data["tags"]]
tabs.append('<span class="sep" aria-hidden="true"></span>')
tabs += [tab(c["id"], c["label"]) for c in data["categories"]]

items = []
for i, p in enumerate(live):
    items.append('<li data-cat="%s" data-tags="%s">%s</li>' % (
        e(p.get("cat") or ""), e(" ".join(p.get("tags", []) + (["story"] if p.get("story") else []))),
        card(p, lazy=True)))

stories = "".join(
    '<li><a class="tale" href="%s">%s<h3>%s</h3><p class="meta">%s</p></a></li>' % (
        page_url(p), art(p), e(h["hook"]), e(p["brand"] + " " + p["name"]))
    for h, p in ((h, by_slug[h["slug"]]) for h in data["home_stories"]))
stories = ('<section class="wrap row" id="stories" aria-labelledby="stories-h"><div class="row-head">'
           '<h2 id="stories-h">Picks with a story</h2><a id="all-stories" href="#story">All %d stories</a></div>'
           '<ul class="tales">%s</ul></section>') % (sum(1 for p in live if p.get("story")), stories)
newest = ('<section class="wrap row" id="newest" aria-labelledby="newest-h"><div class="row-head">'
          '<h2 id="newest-h">Newest</h2></div><ul class="grid four">%s</ul></section>') % "".join(
    "<li>%s</li>" % card(by_slug[s], lazy=True) for s in data["newest"][:4])

home_schema = {
    "@context": "https://schema.org",
    "@graph": [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": "Worth Owning",
         "inLanguage": "en-US", "publisher": {"@id": SITE + "#org"}},
        {"@type": "Organization", "@id": SITE + "#org", "name": "Worth Owning", "url": SITE,
         "logo": SITE + "logo.png"},
        {"@type": "CollectionPage", "@id": SITE + "#page", "url": SITE,
         "name": "Worth Owning · Buy it for life gear, Japanese tools and stainless steel",
         "isPartOf": {"@id": SITE + "#website"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(live), "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "name": p["brand"] + " " + p["name"],
              "url": SITE.rstrip("/") + page_url(p)}
             for i, p in enumerate(live)]}},
    ],
}

# One footer for every page: the affiliate notice lives here, not in its own section.
FOOTER = (
    '<footer class="wrap foot">\n'
    '  <p class="notice">Some links are affiliate links, so I may earn a commission if you buy through them.%s '
    'Picks are chosen for quality, based on reviews, materials and the maker\'s track record.%s</p>\n'
    '  <p class="lists">Lists: %s</p>\n'
    '  <div class="foot-row"><a class="wordmark" href="/"><img class="mark" src="/logo-mark.webp" width="32" height="32" alt="">Worth Owning</a>'
    '<span>© 2026 · worthowning.net</span></div>\n'
    '</footer>') % (
    " As an Amazon Associate I earn from qualifying purchases." if TAG else "",
    " This site uses Google Analytics to count visits and clicks on store links." if data.get("ga_id") else "",
    ", ".join('<a href="%s">%s</a>' % (collection_url(c), e(c["label"])) for c in collections))

home = HOME
for k, v in {
    "{{CSS}}": CSS,
    "{{STORIES}}": stories,
    "{{GUIDES}}": guide_list(guides, "Guides", "guides"),
    "{{NEWEST}}": newest,
    "{{TABS}}": "".join(tabs),
    "{{GRID}}": "\n      " + "\n      ".join(items) + "\n    ",
    "{{FOOTER}}": FOOTER,
    "{{SCHEMA}}": json_ld(home_schema),
    "{{ANALYTICS}}": analytics(),
}.items():
    home = home.replace(k, v)
open("index.html", "w", encoding="utf-8").write(home)


# ---------- product pages ----------

USE_TAGS = {"travel"}  # tags about what a pick is for, which say more than its category
linked = dict.fromkeys(by_slug, 0)

def related(p, n=4):
    """Picks for the same use first, then the same category, then other shared tags.
    Ties go to the pick with the fewest links so far, so every pick gets suggested somewhere."""
    def score(q):
        shared = set(p.get("tags", [])) & set(q.get("tags", []))
        return 3 * len(shared & USE_TAGS) + 2 * (q.get("cat") == p.get("cat")) + 0.5 * len(shared - USE_TAGS)
    best = sorted((q for q in live if q is not p), key=lambda q: (-score(q), linked[q["slug"]]))[:n]
    for q in best:
        linked[q["slug"]] += 1
    return best

def related_heading(p, more):
    for t in p.get("tags", []):
        if t in USE_TAGS and all(t in q.get("tags", []) for q in more):
            return "More for %s" % tags[t].lower()
    if p.get("cat") and all(q.get("cat") == p["cat"] for q in more[:3]):
        return "More in %s" % cats[p["cat"]]
    return "More worth owning"

def describe(p):
    if has_copy(p):
        text = " ".join(s.strip() for s in p["why"] if s.strip())
        if len(text) > 158:
            text = text[:155].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
        return text
    return "%s %s, one of the picks on Worth Owning: a short list of buy it for life gear." % (
        p["brand"], p["name"])

if os.path.isdir("picks"):
    shutil.rmtree("picks")  # rebuilt from scratch so removed picks disappear

for p in live:
    url, rel, paid = store_link(p)
    full_url = SITE.rstrip("/") + page_url(p)
    cat = p.get("cat")

    crumbs = '<a href="/">Worth Owning</a> / '
    if cat:
        crumbs += '<a href="%s">%s</a> / ' % (e(filter_url(cat)), e(cats[cat]))
    crumbs += '<span aria-current="page">%s</span>' % e(p["name"])

    chips = "".join('<a href="%s">%s</a>' % (e(filter_url(t)), e(tags[t])) for t in p.get("tags", []) if t in tags)
    chips = '<p class="chips">%s</p>' % chips if chips else ""

    why = "".join("<p>%s</p>" % e(s.strip()) for s in p.get("why", []) if (s or "").strip())
    why = '<div class="why">%s</div>' % why if why else ""

    story = "".join("<p>%s</p>" % e(s.strip()) for s in p.get("story", []) if (s or "").strip())
    if story:
        story = '<section class="story" aria-labelledby="story-h"><h2 id="story-h">The story</h2>%s</section>' % story

    buy = buybar = ""
    if url:
        buy = '<div class="buy">%s</div>' % buy_button(p, "buy")
        # Phones only: the same link, kept on screen while the main button isn't.
        buybar = ('<aside class="buybar" id="buybar" aria-label="Buy"><p><span class="bar-name">%s</span>%s</p>%s</aside>\n'
                  '<script>(function(){var b=document.getElementById("buybar");if(!window.IntersectionObserver)return;'
                  'new IntersectionObserver(function(x){b.classList.toggle("off",x[x.length-1].isIntersecting)})'
                  '.observe(document.getElementById("buy"))})();</script>\n') % (
            e(p["name"]), '<span class="bar-note">Paid link</span>' if paid else "", buy_button(p, "buy-bar"))
        note = []
        if paid:
            note.append("I may earn a commission if you buy through this link, at no extra cost to you.")
        if TAG and is_amazon(p.get("url")):
            note.append("As an Amazon Associate I earn from qualifying purchases.")
        if note:
            buy += '<p class="fineprint">%s</p>' % " ".join(note)

    more = related(p)
    more_html = ""
    if more:
        heading = related_heading(p, more)
        more_html = ('<section class="more" aria-labelledby="more-h"><h2 id="more-h">%s</h2>'
                     '<ul class="grid">%s</ul></section>') % (
            e(heading), "".join("<li>%s</li>" % card(q, lazy=True) for q in more))

    crumb_items = [{"@type": "ListItem", "position": 1, "name": "Worth Owning", "item": SITE}]
    if cat:
        crumb_items.append({"@type": "ListItem", "position": 2, "name": cats[cat], "item": SITE.rstrip("/") + filter_url(cat)})
    crumb_items.append({"@type": "ListItem", "position": len(crumb_items) + 1, "name": p["name"], "item": full_url})
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": full_url, "url": full_url, "name": p["brand"] + " " + p["name"],
         "description": describe(p), "isPartOf": {"@id": SITE + "#website"},
         "primaryImageOfPage": SITE + p["image"] if p.get("image") else None},
        {"@type": "BreadcrumbList", "itemListElement": crumb_items},
    ]}
    if not p.get("image"):
        del schema["@graph"][0]["primaryImageOfPage"]

    seen_in = [g for g in guides if any(it["slug"] == p["slug"] for it in g["items"])]
    in_guides = ""
    if seen_in:
        in_guides = '<p class="in-guides">In the guide%s: %s</p>' % (
            "s" if len(seen_in) > 1 else "",
            ", ".join('<a href="%s">%s</a>' % (guide_url(g), e(g["h1"])) for g in seen_in))

    out = PRODUCT
    for k, v in {
        "{{TITLE}}": e("%s %s · Worth Owning" % (p["brand"], p["name"])),
        "{{OG_TITLE}}": e("%s %s" % (p["brand"], p["name"])),
        "{{DESCRIPTION}}": e(describe(p)),
        "{{URL}}": full_url,
        "{{ROBOTS}}": "index, follow, max-image-preview:large" if has_copy(p) else "noindex, follow",
        "{{OG_IMAGE}}": share_image(p["slug"]),
        "{{OG_ALT}}": e(p["brand"] + " " + p["name"]),
        "{{SCHEMA}}": json_ld(schema),
        "{{ANALYTICS}}": analytics(),
        "{{CSS}}": CSS,
        "{{CRUMBS}}": crumbs,
        "{{ART}}": art(p, extra=" pick-art", priority=True),
        "{{BRAND}}": e(p["brand"]),
        "{{NAME}}": name_html(p["name"]),
        "{{CHIPS}}": chips,
        "{{WHY}}": why,
        "{{BUY}}": buy,
        "{{STORY}}": story,
        "{{IN_GUIDES}}": in_guides,
        "{{MORE}}": more_html,
        "{{FOOTER}}": FOOTER,
        "{{BUYBAR}}": buybar,
    }.items():
        out = out.replace(k, v)
    os.makedirs("picks/" + p["slug"], exist_ok=True)
    open("picks/%s/index.html" % p["slug"], "w", encoding="utf-8").write(out)


# ---------- redirects for renamed picks ----------

for p in live:
    for old in p.get("old_slugs", []):
        to = SITE.rstrip("/") + page_url(p)
        os.makedirs("picks/" + old, exist_ok=True)
        open("picks/%s/index.html" % old, "w", encoding="utf-8").write(
            '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Moved</title>'
            '<link rel="canonical" href="%s"><meta http-equiv="refresh" content="0; url=%s"></head>'
            '<body><p>This pick moved to <a href="%s">a new page</a>.</p></body></html>\n' % (to, page_url(p), page_url(p)))


# ---------- guides ----------

def paras(items):
    return "".join("<p>%s</p>" % e(s) for s in items)

def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)

if os.path.isdir("guides"):
    shutil.rmtree("guides")

for g in guides:
    full_url = SITE.rstrip("/") + guide_url(g)
    picks = [(it, by_slug[it["slug"]]) for it in g["items"]]
    table = "<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
        "".join('<th scope="col">%s</th>' % e(h) for h in g["table"]["head"]),
        "".join('<tr><th scope="row"><a href="#%s">%s</a></th>%s</tr>' % (
            e(r["slug"]), e(r["cells"][0]), "".join("<td>%s</td>" % e(c) for c in r["cells"][1:]))
            for r in g["table"]["rows"]))
    items = "".join(
        '<section class="g-item" id="%s"><a class="g-art" href="%s">%s</a><div>'
        '<h2>%s</h2><p class="meta">%s</p><div class="why">%s</div>'
        '<div class="buy">%s<a class="g-more" href="%s">%s</a></div></div></section>' % (
            e(p["slug"]), page_url(p), art(p, lazy=i > 0), e(it["heading"]),
            e(p["brand"] + " " + p["name"]), paras(it["text"]), buy_button(p), page_url(p),
            "Read the full story" if p.get("story") else "More about this pick")
        for i, (it, p) in enumerate(picks))
    note = "I may earn a commission if you buy through the links on this page, at no extra cost to you."
    if TAG and any(is_amazon(p.get("url")) for _, p in picks):
        note += " As an Amazon Associate I earn from qualifying purchases."
    sources = ", ".join('<a href="%s" rel="noopener">%s</a>' % (e(s["url"]), e(s["name"])) for s in g.get("sources", []))
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "@id": full_url + "#article", "headline": g["h1"], "description": g["description"],
         "url": full_url, "mainEntityOfPage": full_url, "image": share_image(g["slug"]), "inLanguage": "en-US",
         "datePublished": g["published"], "dateModified": g["updated"],
         "author": {"@id": SITE + "#org"},
         "publisher": {"@type": "Organization", "@id": SITE + "#org", "name": "Worth Owning", "url": SITE,
                       "logo": SITE + "logo.png"},
         "isPartOf": {"@id": SITE + "#website"}},
        {"@type": "ItemList", "numberOfItems": len(picks), "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": p["brand"] + " " + p["name"],
             "url": SITE.rstrip("/") + page_url(p)} for i, (_, p) in enumerate(picks)]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Worth Owning", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": g["h1"], "item": full_url}]},
    ]}
    out = GUIDE
    for k, v in {
        "{{TITLE}}": e(g["title"] + " · Worth Owning"),
        "{{OG_TITLE}}": e(g["title"]),
        "{{DESCRIPTION}}": e(g["description"]),
        "{{URL}}": full_url,
        "{{OG_IMAGE}}": share_image(g["slug"]),
        "{{OG_ALT}}": e(g["h1"]),
        "{{SCHEMA}}": json_ld(schema),
        "{{ANALYTICS}}": analytics(),
        "{{CSS}}": CSS,
        "{{CRUMBS}}": '<a href="/">Worth Owning</a> / <a href="/#guides">Guides</a> / <span aria-current="page">%s</span>' % e(g["label"]),
        "{{H1}}": e(g["h1"]),
        "{{META}}": '%d picks · Updated <time datetime="%s">%s</time>' % (len(picks), g["updated"], nice_date(g["updated"])),
        "{{NOTE}}": note,
        "{{INTRO}}": paras(g["intro"]),
        "{{TABLE_TITLE}}": e(g["table_title"]),
        "{{TABLE}}": table,
        "{{ITEMS}}": items,
        "{{OUTRO_TITLE}}": e(g["outro_title"]),
        "{{OUTRO}}": paras(g["outro"]),
        "{{SOURCES}}": '<p class="sources">Sources: %s.</p>' % sources if sources else "",
        "{{MORE}}": guide_list([q for q in guides if q is not g], "More guides", "more-guides"),
        "{{FOOTER}}": FOOTER,
    }.items():
        out = out.replace(k, v)
    os.makedirs("guides/" + g["slug"], exist_ok=True)
    open("guides/%s/index.html" % g["slug"], "w", encoding="utf-8").write(out)


# ---------- collections ----------

if os.path.isdir("collections"):
    shutil.rmtree("collections")

for c in collections:
    full_url = SITE.rstrip("/") + collection_url(c)
    groups = [(gr["heading"], gr["text"], [by_slug[s] for s in gr["picks"]]) for gr in c["groups"]]
    picks = [p for _, _, ps in groups for p in ps]
    extra = [p for p in live if in_filter(p, c["filter"]) and p not in picks]
    if extra:
        print("Not in a group yet in collection %s: %s" % (c["slug"], ", ".join(p["slug"] for p in extra)))
        groups.append(("Also on this list", "", extra))
        picks += extra
    note = "I may earn a commission if you buy through the links on these pages, at no extra cost to you."
    if TAG and any(is_amazon(p.get("url")) for p in picks):
        note += " As an Amazon Associate I earn from qualifying purchases."
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": full_url, "url": full_url, "name": c["h1"], "description": c["description"],
         "inLanguage": "en-US", "isPartOf": {"@id": SITE + "#website"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(picks), "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "name": p["brand"] + " " + p["name"],
              "url": SITE.rstrip("/") + page_url(p)} for i, p in enumerate(picks)]}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Worth Owning", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": c["label"], "item": full_url}]},
    ]}
    out = COLLECTION
    for k, v in {
        "{{TITLE}}": e(c["title"] + " · Worth Owning"),
        "{{OG_TITLE}}": e(c["title"]),
        "{{DESCRIPTION}}": e(c["description"]),
        "{{URL}}": full_url,
        "{{OG_IMAGE}}": share_image(c["slug"]),
        "{{OG_ALT}}": e(c["h1"]),
        "{{SCHEMA}}": json_ld(schema),
        "{{ANALYTICS}}": analytics(),
        "{{CSS}}": CSS,
        "{{CRUMBS}}": '<a href="/">Worth Owning</a> / <span aria-current="page">%s</span>' % e(c["label"]),
        "{{H1}}": e(c["h1"]),
        "{{META}}": "%d picks" % len(picks),
        "{{NOTE}}": note,
        "{{INTRO}}": paras(c["intro"]),
        "{{GROUPS}}": "\n    ".join(
            '<section class="c-group" aria-labelledby="g%d"><h2 id="g%d">%s</h2>%s<ul class="grid">%s</ul></section>' % (
                i, i, e(h), "<p>%s</p>" % e(t) if t else "",
                "".join("<li>%s</li>" % card(p, lazy=i > 0) for p in ps))
            for i, (h, t, ps) in enumerate(groups)),
        "{{MORE}}": guide_list([g for s in c["guides"] for g in guides if g["slug"] == s], "Read more", "more-guides"),
        "{{FOOTER}}": FOOTER,
    }.items():
        out = out.replace(k, v)
    os.makedirs("collections/" + c["slug"], exist_ok=True)
    open("collections/%s/index.html" % c["slug"], "w", encoding="utf-8").write(out)


# ---------- page not found ----------
# Served at whatever address was typed, so every link and file in it must start with "/".

out = NOT_FOUND
for k, v in {
    "{{TITLE}}": "Page not found · Worth Owning",
    "{{DESCRIPTION}}": "That page doesn't exist on Worth Owning.",
    "{{ANALYTICS}}": analytics(),
    "{{CSS}}": CSS,
    "{{COUNT}}": str(len(live)),
    "{{CARDS}}": "".join("<li>%s</li>" % card(by_slug[h["slug"]], lazy=False) for h in data["home_stories"]),
    "{{MORE}}": guide_list(guides, "Or read a guide", "more-guides"),
    "{{FOOTER}}": FOOTER,
}.items():
    out = out.replace(k, v)
open("404.html", "w", encoding="utf-8").write(out)


# ---------- sitemap and robots ----------

today = datetime.date.today().isoformat()
urls = [SITE] + [SITE.rstrip("/") + guide_url(g) for g in guides] + [SITE.rstrip("/") + collection_url(c) for c in collections] + [SITE.rstrip("/") + page_url(p) for p in live if has_copy(p)]
open("sitemap.xml", "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (u, today) for u in urls)
    + "</urlset>\n")
open("robots.txt", "w", encoding="utf-8").write(
    "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % SITE)

written = sum(1 for p in live if has_copy(p))
print("Built index.html, %d guides, %d collections and %d pick pages (%d with copy, %d waiting on copy and set to noindex)"
      % (len(guides), len(collections), len(live), written, len(live) - written))
