// Makes the 1200x630 pictures that show up when someone shares a link:
//   share/<slug>.jpg for every live pick, guide and collection, and share/home.jpg for the home page.
// Run it after adding a pick or guide, or changing a name or photo, then run build.py:
//   node tools/share.js            all of them
//   node tools/share.js some-slug  just the ones named
// Needs Playwright with Chromium, and internet access for the site's fonts.
const fs = require("fs"), path = require("path");
const { chromium } = require("playwright");
process.chdir(path.join(__dirname, ".."));

const read = f => JSON.parse(fs.readFileSync(f, "utf8"));
const picks = read("products.json").products.filter(p => !p.pending && p.image);
const guides = read("guides.json").guides;
const collections = read("collections.json").collections;
const bySlug = Object.fromEntries(picks.map(p => [p.slug, p]));
const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const TYPES = { ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg" };
const uri = f => `data:${TYPES[path.extname(f)]};base64,${fs.readFileSync(f).toString("base64")}`;
const fonts = fs.readFileSync("src/page.html", "utf8").match(/<link[^>]+fonts\.googleapis\.com\/css2[^>]+>/)[0];
const owl = uri("logo-mark.webp");

const CSS = `
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#f1f1ef;color:#141615;font-family:"Hanken Grotesk";display:flex;gap:56px;padding:60px}
.text{flex:1;min-width:0;display:flex;flex-direction:column}
.mark{display:flex;align-items:center;gap:16px;font:italic 400 34px/1 "Bodoni Moda"}
.mark img{height:72px}
.mid{flex:1;display:flex;flex-direction:column;justify-content:center;gap:20px}
.over{font-size:26px;color:#5c625f}
h1{font:400 76px/1.04 "Bodoni Moda";letter-spacing:-.01em;text-wrap:balance}
h1 span{white-space:nowrap}
.site{font-size:26px;color:#1f4a3c}
.tile{background:#fff;border-radius:24px;display:flex;align-items:center;justify-content:center}
.tile img{max-width:100%;max-height:100%;object-fit:contain}
.one{width:510px;height:510px;padding:48px}
.four{width:510px;height:510px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:18px}
.four .tile{padding:26px;min-width:0;min-height:0}`;

// Keeps "2-Tier" and "16 oz" from splitting across two lines.
const keep = s => esc(s).replace(/\d[\d.]* (?:oz|ml|mm|in\.|inch|Cup|Pack|x \d+)(?![a-z])|\S+-\S+/g, "<span>$&</span>");

const page = (over, title, art) => `<!doctype html><meta charset="utf-8">${fonts}<style>${CSS}</style>
<div class="text"><div class="mark"><img src="${owl}">Worth Owning</div>
<div class="mid"><p class="over">${esc(over)}</p><h1>${keep(title)}</h1></div><p class="site">worthowning.net</p></div>${art}`;
const tile = (p, cls = "") => `<div class="tile ${cls}"><img src="${uri(p.image)}"></div>`;

const four = slugs => `<div class="four">${slugs.map(s => tile(bySlug[s])).join("")}</div>`;
const jobs = [
  { slug: "home", html: page("Japanese craft, steel and travel gear", "A short list of things worth owning",
    four(["bialetti-moka-express-6-cup", "seiko-prospex-alpinist-spb155", "osprey-farpoint-40-travel-pack", "zippo-brushed-chrome-lighter"])) },
  ...guides.map(g => ({ slug: g.slug, html: page(`Guide · ${g.items.length} picks`, g.h1,
    four(g.share || g.items.slice(0, 4).map(i => i.slug))) })),
  ...collections.map(c => ({ slug: c.slug, html: page(c.label, c.h1, four(c.share)) })),
  ...picks.map(p => ({ slug: p.slug, html: page(p.brand, p.name, tile(p, "one")) })),
];
const only = process.argv.slice(2);
const todo = only.length ? jobs.filter(j => only.includes(j.slug)) : jobs;
if (only.length > todo.length) throw new Error("Unknown slug in: " + only.join(", "));

(async () => {
  fs.mkdirSync("share", { recursive: true });
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1200, height: 630 } });
  await Promise.all([0, 1, 2, 3].map(async () => {
    const tab = await ctx.newPage();
    for (let j; (j = todo.shift());) {
      await tab.setContent(j.html, { waitUntil: "load" });
      const problem = await tab.evaluate(async () => {
        const loaded = await Promise.all(['italic 400 34px "Bodoni Moda"', '400 76px "Bodoni Moda"', '400 26px "Hanken Grotesk"'].map(f => document.fonts.load(f)));
        if (loaded.some(l => !l.length)) return "site fonts did not load";
        await Promise.all([...document.images].map(i => i.decode()));
        const h = document.querySelector("h1"), mid = document.querySelector(".mid");
        const fits = () => h.scrollWidth <= h.clientWidth && mid.scrollHeight <= mid.clientHeight && h.offsetHeight <= 270;
        for (let s = 76; s > 40 && !fits(); s -= 2) h.style.fontSize = s + "px";
        return fits() ? "" : "title does not fit";
      });
      if (problem) throw new Error(j.slug + ": " + problem);
      await tab.screenshot({ path: `share/${j.slug}.jpg`, type: "jpeg", quality: 86 });
    }
  }));
  await browser.close();
  console.log("Made", fs.readdirSync("share").length, "share images");
})().catch(e => { console.error(e.message); process.exit(1); });
