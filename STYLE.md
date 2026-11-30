# Worth Owning style file

Read this before changing anything visual. Replace every default token (font,
color, radius, shadow, spacing) with the values here before placing anything.
Tokens live in `src/style.css` under `:root`; run `python3 build.py` after.

> Status: direction only. The current site still uses the older cool grey and
> green tokens and the three-across white card grid. This file describes where
> it should go.

## References (described, not copied)

1. **A Japanese hardware shop catalog.** Objects photographed on a plain warm
   plate, set in a loose grid with lots of air, a small caption under each.
   No frames around products; the plate is the frame.
2. **Brushed stainless steel.** Cool, quiet, a little blue in the highlights.
   That's where the single accent comes from.
3. **A museum wall label.** Name in a refined serif, maker and price in small
   sans, a short paragraph of why. Reads like a recommendation, not an ad.

## Space

- Page max width 1240px, gutter `clamp(18px, 4vw, 44px)`.
- Products sit directly on the page. Separate rows with space (64px+) or a
  1px `--line` rule, never with card backgrounds or borders.
- Product image plate: `--plate` color, square, no border, no radius over 4px.
- Caption sits under the plate: name, then maker / price on one muted line.

## Type

- Display serif (Bodoni Moda) for the headline and product names only.
- Sans (Hanken Grotesk) for everything else: nav, filters, prices, captions.
- No third typeface.

## Color: Stone ramp (OKLCH, hue 75) plus one Steel accent (hue 245)

Light (default):

| Token | Ramp step | OKLCH | Hex | Use |
|---|---|---|---|---|
| `--paper` | stone 100 | 0.950 0.006 75 | #f1eeea | page |
| `--plate` | stone 200 | 0.905 0.008 75 | #e3dfda | product image plate |
| `--line` | stone 300 | 0.840 0.009 75 | #cecac4 | rules |
| `--muted` | stone 600 | 0.500 0.010 75 | #67635d | maker, price, captions (5.2:1) |
| `--ink` | stone 900 | 0.225 0.007 75 | #1e1b18 | text (14.8:1) |
| `--accent` | steel 700 | 0.42 0.06 245 | #30506c | links, active filter, focus (7.3:1) |

Dark:

| Token | Ramp step | OKLCH | Hex |
|---|---|---|---|
| `--paper` | stone 950 | 0.180 0.006 75 | #13110f |
| `--plate` | stone 900 | 0.225 0.007 75 | #1e1b18 |
| `--line` | stone 700 | 0.400 0.009 75 | #4b4742 |
| `--muted` | stone 400 | 0.720 0.009 75 | #a8a49e |
| `--ink` | stone 100 | 0.950 0.006 75 | #f1eeea |
| `--accent` | steel 300 | 0.78 0.04 245 | #a3bbd0 |

To add a shade, keep the hue and move only lightness. Check contrast (4.5:1
for text) on any new pair.

## Banned

- No pure `#fff` page or card backgrounds. Paper is stone 100.
- No cool or green-tinted grays. Every neutral uses hue 75.
- No card grid: no white boxes, borders or shadows around products.
- No colored "Buy" buttons. The store link is a text link in `--accent`.
- No sale badges, star ratings, or urgency copy.
- No hero with two buttons. No third typeface.

## Loop for any change

1. Write the layout in words first.
2. Build it.
3. Screenshot it.
4. List 5 things a default affiliate or Shopify template also has. Fix each.
   Repeat until the list is empty.
