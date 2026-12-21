#!/usr/bin/env python3
"""Render signers/index.html from data/show_goals/hat_signatures.tsv.

Replaces the hand-maintained "Who Has Signed This Hat?" Google Doc (#412):
Google's forced mobile renderer clipped the doc's margins in Firefox and
dropped its banner entirely in Chrome, and the doc drifted from the TSV
(the actual completeness authority) because Routine 2's manual append step
was easy to skip. This script is deterministic - identical inputs produce
byte-identical output - so CI can run it after every input change with
nothing to hand-maintain, and --check lets CI (or a person) catch drift
without diffing by eye.

Inputs: hat_signatures.tsv, venues.tsv, venue_aliases.tsv, tools/signers/signers.yaml, the
repo-root config.yaml (site.pages_base and site.title, for the absolute URLs
in the head), and data/artist_modal_index.json (to decide which names can
open the artist modal).

Usage:
    python3 tools/signers/render_signers.py            # write signers/index.html
    python3 tools/signers/render_signers.py --check     # exit 1 if the committed
                                                          # file doesn't match a
                                                          # fresh render
    python3 tools/signers/render_signers.py --variant guitar-women
                                                          # write a curated subset
                                                          # (see Variants below)

Variants: tools/signers/variants/<name>.yaml names a subset of the signers in
a hand-picked order, with its own title and output filenames. A variant page
uses the same template and the same per-entry markup as the full list - only
the selection and the order differ, and the entries are not grouped by year.
The full page ignores variants entirely, so adding one never changes
signers/index.html.

Run from the repo root - every path below is relative to it.
"""
import argparse
import csv
import html
import json
import re
import struct
import sys
import unicodedata
from collections import OrderedDict
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
HAT_SIGNATURES_TSV = REPO_ROOT / "data" / "show_goals" / "hat_signatures.tsv"
VENUES_TSV = REPO_ROOT / "data" / "venues.tsv"
VENUE_ALIASES_TSV = REPO_ROOT / "data" / "venue_aliases.tsv"
ARTIST_INDEX_JSON = REPO_ROOT / "data" / "artist_modal_index.json"
SITE_CONFIG_YAML = REPO_ROOT / "config.yaml"
CONFIG_YAML = Path(__file__).resolve().parent / "signers.yaml"
TEMPLATE_HTML = Path(__file__).resolve().parent / "signers.template.html"
OUTPUT_HTML = REPO_ROOT / "signers" / "index.html"
VARIANTS_DIR = Path(__file__).resolve().parent / "variants"
# The only signers.yaml keys a variant file may override.
VARIANT_OVERRIDES = ("title", "description", "print_pdf")


def load_tsv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_site_config():
    """The two values the head needs from the repo-root config.yaml, so a fork
    sets them once there rather than a second time in signers.yaml."""
    with open(SITE_CONFIG_YAML, encoding="utf-8") as f:
        site = (yaml.safe_load(f) or {}).get("site") or {}
    for key in ("pages_base", "title"):
        if not site.get(key):
            sys.exit(f"config.yaml: site.{key} is missing - the page head needs it "
                      f"to build absolute canonical and og: URLs.")
    return {"pages_base": str(site["pages_base"]).rstrip("/"), "title": str(site["title"])}


def load_config():
    with open(CONFIG_YAML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    for key in ("banner_svg", "playlist_qr", "site_qr", "page_qr", "og_image"):
        asset_path = REPO_ROOT / cfg[key]
        if not asset_path.is_file():
            # A silently-missing banner is exactly the Chrome bug this page
            # replaces (#412) - fail the build rather than ship a hole.
            sys.exit(f"signers.yaml -> {key}: {cfg[key]} does not exist at "
                      f"{asset_path} - the build refuses to ship a missing asset.")

    # A stored QR's <desc> records the URL it was generated from
    # (tools/signers/make_qr.py). Compare that against the configured URL so a
    # config edit that forgets to regenerate the QR fails loudly here
    # instead of shipping a QR that points somewhere else. The site QR is not
    # checked: it carries a logo and encodes the site root, not a config value.
    for qr_key, url_key in (("playlist_qr", "playlist_url"), ("page_qr", "page_url")):
        qr_svg = (REPO_ROOT / cfg[qr_key]).read_text(encoding="utf-8")
        m = re.search(r"<desc>(.*?)</desc>", qr_svg, re.DOTALL)
        qr_url = m.group(1).strip() if m else None
        if qr_url != cfg[url_key]:
            sys.exit(f"{cfg[qr_key]} encodes {qr_url!r} but signers.yaml's "
                      f"{url_key} is {cfg[url_key]!r} - regenerate the QR: "
                      f"python3 tools/signers/make_qr.py '{cfg[url_key]}' {cfg[qr_key]}")
    return cfg


def png_size(path):
    """(width, height) from the PNG header - no image library needed."""
    head = Path(path).read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        sys.exit(f"{path} is not a PNG - og:image must be a PNG or JPEG raster, "
                  f"and this generator only reads PNG headers.")
    return struct.unpack(">II", head[16:24])


def short_venue_names():
    """Venue Name -> Short Name, falling back to the full name when blank
    or when the venue has no venues.tsv row at all (#412, open decision 2:
    only 3 of 20 hat-signing venues currently have Short Name filled in).
    Names listed in venue_aliases.tsv resolve to their canonical row first.
    """
    names = {}
    for row in load_tsv(VENUES_TSV):
        full = row.get("Venue Name", "").strip()
        short = (row.get("Short Name") or "").strip()
        if full:
            names[full] = short or full
    # A signature row may name the venue by an alias ("Live at Hub City Vinyl").
    # Map each alias to its canonical row's display name, so it shortens the
    # same way the canonical name does. A venues.tsv name always wins over an
    # alias of the same spelling, and a fork without the alias file loses nothing.
    if VENUE_ALIASES_TSV.is_file():
        for row in load_tsv(VENUE_ALIASES_TSV):
            alias = (row.get("Alias") or "").strip()
            canon = (row.get("Venue Name") or "").strip()
            if alias and canon:
                names.setdefault(alias, names.get(canon, canon))
    return names


def load_variant(name):
    """tools/signers/variants/<name>.yaml as a dict, validated. Required keys:
    output_html (a bare filename, written next to index.html so the template's
    ../ asset paths still resolve), print_pdf, and signers (the ordered list)."""
    path = VARIANTS_DIR / f"{name}.yaml"
    if not path.is_file():
        known = sorted(p.stem for p in VARIANTS_DIR.glob("*.yaml")) if VARIANTS_DIR.is_dir() else []
        sys.exit(f"no variant named {name!r} - expected {path.relative_to(REPO_ROOT)}. "
                  f"Known variants: {', '.join(known) or 'none'}.")
    with open(path, encoding="utf-8") as f:
        variant = yaml.safe_load(f) or {}
    for key in ("output_html", "print_pdf", "signers"):
        if not variant.get(key):
            sys.exit(f"{path.relative_to(REPO_ROOT)}: {key} is missing.")
    for key in ("output_html", "print_pdf"):
        if Path(variant[key]).name != variant[key]:
            sys.exit(f"{path.relative_to(REPO_ROOT)}: {key} must be a bare filename, "
                      f"got {variant[key]!r}.")
    if variant["output_html"] == OUTPUT_HTML.name:
        sys.exit(f"{path.relative_to(REPO_ROOT)}: output_html may not be "
                  f"{OUTPUT_HTML.name} - that is the full list.")
    line_height = variant.get("print_entry_line_height")
    if line_height is not None and not (
            isinstance(line_height, (int, float)) and not isinstance(line_height, bool)
            and 1 <= line_height <= 3):
        sys.exit(f"{path.relative_to(REPO_ROOT)}: print_entry_line_height must be a "
                  f"number from 1 to 3, got {line_height!r}.")
    variant["name"] = name
    return variant


def select_rows(rows, variant):
    """The variant's signers, in the variant's order. Names are compared after
    Unicode NFC normalisation, so an accented name matches whichever form the
    TSV or the YAML happens to store. A listed name with no signature row, or
    one listed twice, fails the build; a signer with more than one row (a
    second signature) contributes the earliest."""
    def key(name):
        return unicodedata.normalize("NFC", (name or "").strip())

    by_name = {}
    for row in rows:  # already in seq order, so the first row seen is the earliest
        by_name.setdefault(key(row["signer"]), row)

    picked, missing, seen = [], [], set()
    for name in variant["signers"]:
        k = key(str(name))
        if k in seen:
            sys.exit(f"variant {variant['name']}: {name!r} is listed twice.")
        seen.add(k)
        if k in by_name:
            picked.append(by_name[k])
        else:
            missing.append(str(name))
    if missing:
        sys.exit(f"variant {variant['name']}: no hat_signatures.tsv row for: "
                  f"{', '.join(missing)} - names must match the signer column exactly.")
    return picked


def variant_print_css(variant):
    """Print-only CSS a variant adds on top of the shared template, or "" when
    it asks for nothing. Two optional keys: print_playlist_footer: false hides
    the playlist QR footer, and print_entry_line_height sets the line spacing
    of the list (the template's own value suits the full list, which has to
    fit far more names on the sheet)."""
    rules = []
    if variant.get("print_playlist_footer") is False:
        rules.append(".page-footer{display:none;}")
    if variant.get("print_entry_line_height") is not None:
        rules.append(f".entry{{line-height:{variant['print_entry_line_height']};}}")
    if not rules:
        return ""
    return "  /* Variant overrides (" + variant["name"] + ") */\n  @media print{\n" \
        + "".join(f"    {rule}\n" for rule in rules) + "  }\n"


def output_html_path(variant=None):
    return OUTPUT_HTML.parent / variant["output_html"] if variant else OUTPUT_HTML


def fmt_date(iso_date):
    """'2023-09-08' -> '9/8/23' (matches the source doc's own format)."""
    y, m, d = (int(p) for p in iso_date.split("-"))
    return f"{m}/{d}/{y % 100}"


# --- artist modal links -----------------------------------------------------

def am_norm(s):
    """Port of amNorm() in artist-modal.js (itself a mirror of norm() in
    scripts/build_artist_index.py): de-invert "Lone Bellow, The", drop accents,
    lowercase, drop one leading article, punctuation to space, collapse
    whitespace. The index is keyed by this, so a name resolves here exactly when
    it would resolve in the browser."""
    s = (s or "").strip()
    m = re.match(r"^(.*),\s+(the|a|an)$", s, re.I)
    if m:
        s = m.group(2) + " " + m.group(1)
    s = unicodedata.normalize("NFKD", s)
    # Combining diacritical marks, U+0300 to U+036F. Spelled with chr() so the
    # range survives write paths that decode unicode escapes in source text.
    s = re.sub("[" + chr(0x0300) + "-" + chr(0x036F) + "]", "", s).lower()
    s = re.sub(r"^\s*(the|a|an)\s+", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_artist_index():
    """(artists, aliases) from the modal index, or ({}, {}) with a warning when
    it is absent - a fork without the modal still gets a working, unlinked page."""
    if not ARTIST_INDEX_JSON.is_file():
        print(f"signers: {ARTIST_INDEX_JSON.relative_to(REPO_ROOT)} not found - "
              f"rendering without artist links.", file=sys.stderr)
        return {}, {}
    data = json.loads(ARTIST_INDEX_JSON.read_text(encoding="utf-8"))
    return data.get("artists", {}), data.get("aliases", {})


def resolve_slug(name, artists, aliases):
    """The modal's own lookup: amNorm key, else the alias map. None if unknown."""
    key = am_norm(name)
    rec = artists.get(key)
    if rec is None and key in aliases:
        key = aliases[key]
        rec = artists.get(key)
    if rec is None:
        return None
    return rec.get("slug") or key.replace(" ", "-")


def lookup_slug(name, artists, aliases):
    """(slug, folded). The modal's own lookup first; only when that misses, the
    equivalence recommend_aliases.tsv documents as automatic - "drop a trailing
    ' Band'" - tried in the other direction: 'Jesse Williams' finds the record
    'The Jesse Williams Band'. build_artist_index.py does not apply that rule (it
    keeps 'X' and 'X Band' as separate records, or only the Band form), so a
    bandleader whose act is named for them would otherwise get no link. The slug
    returned is the real record's, so the modal opens exactly that card; `folded`
    tells the caller the plain name was not what matched."""
    slug = resolve_slug(name, artists, aliases)
    if slug is not None:
        return slug, False
    slug = resolve_slug(name + " Band", artists, aliases)
    return (slug, True) if slug is not None else (None, False)


def build_entries_html(rows, venue_short, artists, aliases, group_by_year=True):
    """Group by year (in seq/ledger order, which is already chronological
    in the data) and render each entry. With group_by_year=False the rows are
    rendered as one list in the order given - a variant's hand-picked order is
    not chronological, so year groups would reshuffle it.

    The `notes` column is deliberately
    NOT rendered here - it carries internal photo-panel-tracking shorthand
    ("panel anchor (owner)", raw PXL_ filenames) that was never meant for a
    public page. See #412, open decision 3, for the one case (Talia Segal's
    "RIP") this leaves out - it needs an explicit, documented representation
    before it belongs here, not a public page maintainer parsing free text.

    Modal links: the anchor goes on the band for an "of <band>" attribution
    (Pipkin, Baldino, Browning...), otherwise on the signer's own name. It is a
    plain "#artist/<slug>" anchor - the modal module's hash router opens it - and
    only when the target resolves in the index, so nothing opens an empty
    "unknown artist" card. An unresolved target stays plain text.
    Returns (markup, names that could not be linked, {name: slug} for names that
    matched only through the trailing-Band equivalence).
    """
    unlinked = []
    folded = {}

    def target(label, cls=None):
        slug, via_band = lookup_slug(label, artists, aliases)
        if via_band:
            folded[label] = slug
        text = html.escape(label)
        if slug is None:
            if label not in unlinked:
                unlinked.append(label)
            return f'<span class="{cls}">{text}</span>' if cls else text
        classes = f"{cls} signer-link" if cls else "signer-link"
        return f'<a class="{classes}" href="#artist/{html.escape(slug, quote=True)}">{text}</a>'

    years = OrderedDict()
    if group_by_year:
        for row in rows:
            years.setdefault(row["show_date"][:4], []).append(row)
    else:
        years[None] = list(rows)

    out = []
    for year, entries in years.items():
        if year is None:
            out.append('    <section class="year-group">\n      <ul class="entry-list">')
        else:
            out.append(f'    <section class="year-group">\n      <h2 class="year">{year}</h2>\n      <ul class="entry-list">')
        for r in entries:
            attribution = (r.get("attribution") or "").strip()
            band = re.match(r"^of\s+(.+)$", attribution, re.I)
            if band:
                signer_html = f'<span class="signer">{html.escape(r["signer"])}</span>'
                prefix = html.escape(attribution[:band.start(1)])
                attr_html = f' <span class="attribution">{prefix}{target(band.group(1).strip())}</span>'
            else:
                signer_html = target(r["signer"], "signer")
                attr_html = f' <span class="attribution">{html.escape(attribution)}</span>' if attribution else ""
            venue = html.escape(venue_short.get(r["venue"], r["venue"]))
            when = fmt_date(r["show_date"])
            out.append(
                f'        <li class="entry">{signer_html}{attr_html}'
                f'<span class="meta">{venue} &middot; {when}</span></li>'
            )
        out.append("      </ul>\n    </section>")
    return "\n".join(out), unlinked, folded


def render(variant=None):
    cfg = load_config()
    site = load_site_config()
    rows = load_tsv(HAT_SIGNATURES_TSV)
    if not rows:
        sys.exit("hat_signatures.tsv has no rows - refusing to render an empty page.")
    rows.sort(key=lambda r: int(r["seq"]))  # ledger order; also the chronological order
    if variant:
        rows = select_rows(rows, variant)
        cfg = {**cfg, **{k: variant[k] for k in VARIANT_OVERRIDES if variant.get(k)}}
        # A variant's order is not chronological, so its date range is the
        # earliest and latest signature among the rows it selected.
        first_date = min(r["show_date"] for r in rows)
        latest_date = max(r["show_date"] for r in rows)
    else:
        first_date, latest_date = rows[0]["show_date"], rows[-1]["show_date"]
    output_html = output_html_path(variant)
    canonical = f"{site['pages_base']}/{OUTPUT_HTML.parent.name}/" + (output_html.name if variant else "")
    venue_short = short_venue_names()
    artists, aliases = load_artist_index()

    template = TEMPLATE_HTML.read_text(encoding="utf-8")
    if variant:
        # Appended at the end of the template's one stylesheet so the rules win
        # over the shared print rules by order. The template itself is left
        # alone, which keeps the full list's output byte-identical.
        if template.count("</style>") != 1:
            sys.exit("signers.template.html no longer has exactly one </style> - "
                      "variant print overrides have nowhere unambiguous to go.")
        template = template.replace("</style>", variant_print_css(variant) + "</style>")
    playlist_url_short = re.sub(r"^https?://", "", cfg["playlist_url"])
    page_url_short = re.sub(r"^https?://", "", cfg["page_url"])
    og_w, og_h = png_size(REPO_ROOT / cfg["og_image"])
    entries_html, unlinked, folded = build_entries_html(
        rows, venue_short, artists, aliases, group_by_year=not variant)
    if folded:
        print("signers: linked through the trailing-Band equivalence: "
              + ", ".join(f"{n} -> {s}" for n, s in folded.items()), file=sys.stderr)
    if unlinked and artists:
        print(f"signers: no artist-modal record for {len(unlinked)} name(s), left as plain "
              f"text: {', '.join(unlinked)}", file=sys.stderr)

    substitutions = {
        "TITLE": html.escape(cfg["title"]),
        "DESCRIPTION": html.escape(cfg["description"]),
        "SITE_TITLE": html.escape(site["title"]),
        "CANONICAL_URL": html.escape(canonical),
        "OG_IMAGE_URL": html.escape(f"{site['pages_base']}/{cfg['og_image']}"),
        "OG_IMAGE_WIDTH": str(og_w),
        "OG_IMAGE_HEIGHT": str(og_h),
        "BANNER_ALT": html.escape(cfg["banner_alt"]),
        "COUNT": str(len(rows)),
        "FIRST_DATE": fmt_date(first_date),
        "LATEST_DATE": fmt_date(latest_date),
        "BANNER_SVG": cfg["banner_svg"],
        "SITE_QR": cfg["site_qr"],
        "PLAYLIST_URL": html.escape(cfg["playlist_url"]),
        "PLAYLIST_URL_SHORT": html.escape(playlist_url_short),
        "BANDCAMP_PLAYLIST_URL": html.escape(cfg["bandcamp_playlist_url"]),
        "PLAYLIST_QR": cfg["playlist_qr"],
        "PAGE_QR": cfg["page_qr"],
        "PAGE_URL_SHORT": html.escape(page_url_short),
        "PRINT_PDF": html.escape(cfg["print_pdf"]),
        "PRINT_PAGE_SIZE": cfg["print_page_size"],
        "PRINT_CONTENT_WIDTH_IN": str(cfg["print_content_width_in"]),
        "PRINT_COLUMN_COUNT": str(cfg["print_column_count"]),
        "ENTRIES": entries_html,
    }
    for key, value in substitutions.items():
        template = template.replace("{{" + key + "}}", value)

    if "{{" in template:
        leftover = re.findall(r"\{\{[A-Z_]+\}\}", template)
        sys.exit(f"unfilled template placeholder(s): {leftover}")

    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true",
                         help="exit 1 if the output file doesn't match a fresh render, without writing")
    parser.add_argument("--variant", metavar="NAME",
                         help="render tools/signers/variants/NAME.yaml instead of the full list")
    args = parser.parse_args()

    variant = load_variant(args.variant) if args.variant else None
    output_html = output_html_path(variant)
    rendered = render(variant)

    if args.check:
        if not output_html.is_file():
            sys.exit(f"{output_html} does not exist - run without --check to create it.")
        current = output_html.read_text(encoding="utf-8")
        if current != rendered:
            rerun = f"python3 {Path(__file__).relative_to(REPO_ROOT)}"
            if variant:
                rerun += f" --variant {variant['name']}"
            sys.exit(f"{output_html} is stale - it doesn't match a fresh render of the current inputs. "
                      f"Run: {rerun}")
        print(f"{output_html.relative_to(REPO_ROOT)} is up to date.")
        return

    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(rendered, encoding="utf-8")
    print(f"wrote {output_html} ({len(rendered)} bytes)")


if __name__ == "__main__":
    main()
