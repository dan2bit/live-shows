#!/usr/bin/env python3
"""
build_fantasy_map.py — reshape the artist-graph data into a speculative-fiction
map model: regions (terrain), districts (neighborhoods), settlements (artists),
and graph edges (kinship, bills, sidemen, taste), with normalized coordinates for a
JS/CSS overlay layer. Routes are NOT derived here: the drawn thoroughfares are hand-
owned in tools/map/edits/thoroughfares.json and rendered by map.html; the graph edges are
emitted as data (graph_edges) for analysis and never as something to draw.

Reads the same sources as tools/research/graph/artist-graph.html:
  recommend_index.json   nodes + name-variant resolver
  artist_spotify.json    lastfm tags (terrain votes) + similar (trail edges)
  related_acts.tsv       hand-maintained kinship (road edges)
  artists.tsv            Via column (road edges), Times Seen / VIP (settlement size)
  seen_with.tsv          recurring sidemen (bridge edges)
  live_shows_current.tsv / history/<year>.tsv   bill edges (river-road edges); attended rows of
                         current credit seen-time like history rows (support acts, most_recent)
  legacy_shows.tsv       the ledger of shows before the history begins (2021): seen counts,
                         bill edges, settlements (issue 468); the map is its first consumer

Lives in tools/map/ and finds its sources in the repo's data/ tree. Run it from
anywhere; the repo root is auto-detected by walking up from this file (or pass
--repo-root explicitly, e.g. against a second checkout).

Output: fantasy_map_data.json (see fantasy_map_schema.md for the contract).
"""
import argparse, ast, csv, hashlib, json, math, os, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

# Community detection's tie-breaking leaks Python's per-process hash seed into
# the layout; pin it (via one self re-exec) so identical inputs give identical maps.
if os.environ.get("PYTHONHASHSEED") != "2026":
    os.environ["PYTHONHASHSEED"] = "2026"
    os.execv(sys.executable, [sys.executable, *sys.argv])

import networkx as nx

SCRIPT_DIR = Path(__file__).resolve().parent

def find_repo_root(start):
    for cand in [start, *start.parents]:
        if (cand / "data" / "recommend_index.json").exists():
            return cand
    return None

ap = argparse.ArgumentParser(description="Reshape artist-graph data into the fantasy-map model.")
ap.add_argument("--repo-root", type=Path, default=None,
                help="live-shows checkout root (default: auto-detect above this script)")
ap.add_argument("--out", type=Path, default=SCRIPT_DIR / "build" / "fantasy_map_data.json",
                help="output JSON path (default: fantasy_map_data.json beside this script)")
ap.add_argument("--prune-overrides", action="store_true",
                help="rewrite map_overrides.json: drop size overrides the builder now agrees "
                     "with and entries that match no settlement; backfill a missing basis")
args = ap.parse_args()

ROOT = args.repo_root or find_repo_root(SCRIPT_DIR) or find_repo_root(Path.cwd())
if ROOT is None or not (ROOT / "data" / "recommend_index.json").exists():
    sys.exit("could not locate the repo root (data/recommend_index.json); pass --repo-root")
DATA = ROOT / "data"
OUT = args.out
RNG_SEED = 2026

# ---------------------------------------------------------------- canvas + regions
CANVAS = {"w": 1000, "h": 700}

# Terrain archetypes. Anchors/ellipses are layout hints in canvas units; the
# design layer is free to warp them to the painted background (use region_uv).
REGIONS = {
    "delta_coast": {
        "label": "Delta Coast",
        "terrain": "coastal tidewater — estuary, levees, shotgun porches",
        "label_xy": (327, 633), "label_size": 15,
        "anchor": (308, 598), "rx": 172, "ry": 52,
        "toponym_suffixes": ["Haven", "Quay", "Levee", "Landing", "Shoals"],
        "toponym_prefixes": ["Port "],
    },
    "amplified_range": {
        "label": "Amplified Range",
        "terrain": "high mountains — basalt cliffs, feedback storms",
        "label_xy": (687, 206), "label_size": 18,
        "anchor": (790, 205), "rx": 175, "ry": 125,
        "toponym_suffixes": ["Crag", "Pass", "Summit", "Overdrive", "Ridge"],
        "toponym_prefixes": ["Mount "],
    },
    "slide_foothills": {
        "label": "Steel Foothills",
        "terrain": "foothills - slide scarps, steel terraces, bottleneck switchbacks",
        "label_xy": (606, 323), "label_size": 13,
        "anchor": (648, 398), "rx": 58, "ry": 118,
        "toponym_suffixes": ["Scarp", "Terrace", "Rise", "Switchback", "Bend"],
        "toponym_prefixes": ["Steel "],
    },
    "heartland": {
        "label": "Heartland",
        "terrain": "farmland plains — wheat, gravel roads, grain towers",
        "label_xy": (307, 483), "label_size": 18,
        "anchor": (420, 480), "rx": 190, "ry": 118,
        "toponym_suffixes": ["Hollow", "Fields", "Prairie", "Crossing", "Silo"],
        "toponym_prefixes": [],
    },
    "river_port": {
        "label": "Secondline<br/>Riverlands",
        "terrain": "riverside port — wharves, brass balconies, paddle steam",
        "label_xy": (594, 608), "label_size": 15,
        "anchor": (598, 545), "rx": 125, "ry": 78,
        "toponym_suffixes": ["Wharf", "Landing", "Parade", "Bend", "Ward"],
        "toponym_prefixes": [],
    },
    "quiet_woods": {
        "label": "Quiet Woods",
        "terrain": "forest and lakes — pine shade, cabin lights, still water",
        "label_xy": (495, 307), "label_size": 17,
        "anchor": (480, 318), "rx": 172, "ry": 112,
        "toponym_suffixes": ["Glen", "Hollow", "Lake", "Grove", "Vale"],
        "toponym_prefixes": [],
    },
    "outer_isles": {
        "label": "Outer Isles",
        "terrain": "offshore archipelago continuing the range's line north - ferry weather, distant genres",
        "label_xy": (872, 120), "label_size": 15,
        "anchor": (900, 62), "rx": 88, "ry": 48,
        "toponym_suffixes": ["Isle", "Skerry", "Sound", "Rock"],
        "toponym_prefixes": ["Isle of "],
    },
}

# Waterway suggestions (polylines, canvas units). The design layer may redraw;
# nothing downstream references these by id.
WATERWAYS = [
    {"id": "the_bigmuddy", "label": "The Big Muddy",
     "points": [(672, 306), (640, 348), (618, 422), (612, 478), (628, 546), (642, 606)],
     "note": "rises at the heel where the massif's short torrents gather below the Steel Foothills, then runs the body's southeast seam to the bay that bites the bottom curve"},
    {"id": "slowhand_creek", "label": "Slowhand Creek",
     "points": [(585, 372), (600, 424), (612, 470)],
     "note": "short run out of the forest lake on the upper bout, joining the Big Muddy at the seam"},
    {"id": "the_forest_lake", "label": "The Source", "names": ["The Source"],
     "points": [(585, 372)],
     "note": "lake in the Quiet Woods at the creek's source; sits where a neck pickup would"},
    {"id": "the_shoulder_lakes", "label": "The Shoulder Lakes", "names": ["Giddens Pool", "Lake Vega"],
     "points": [(430, 246), (358, 318)],
     "note": "the two big lakes on the upper bout's shoulder; each carries a sizable Quiet Woods settlement on its shore"},
    {"id": "the_parade", "label": "The Parade",
     "points": [(505, 560), (562, 584), (614, 600)],
     "note": "the second river into the bay, draining the knob-lake country along the lower bout; Second Line's twin waterfront with the Big Muddy"},
    {"id": "the_knob_lakes", "label": "The Knob Lakes", "names": ["Volume", "Tone"],
     "points": [(468, 540), (505, 560)],
     "note": "two small lakes on the lower bout, roughly where the knobs would sit"},
    {"id": "the_sound", "label": "The Wide Water",
     "points": [(0, 690), (320, 678), (640, 685), (1000, 682)],
     "note": "the southern sea below the body's bottom curve; the bay opens off it"},
    {"id": "the_north_reach", "label": "The North Reach",
     "points": [(0, 60), (400, 90), (700, 60), (1000, 40)],
     "note": "the northern sea flanking the neck; the Outer Isles are the pegs off the headstock"},
    {"id": "the_west_water", "label": "The West Water",
     "points": [(60, 120), (70, 300), (55, 480), (75, 620)],
     "note": "open sea west of the body; fjord fingers cut the waist on the northwest side"},
    {"id": "the_east_shore", "label": "The East Shore",
     "points": [(940, 200), (880, 360), (800, 480), (740, 570)],
     "note": "the sea southeast of the neck; its cut toward the bay defines the body's seam side"},
]

# tag keyword -> (region, weight). Substring match on lowercased tags.
TAG_VOTES = [
    ("delta blues", "delta_coast", 4), ("acoustic blues", "delta_coast", 3),
    ("country blues", "delta_coast", 3), ("piedmont", "delta_coast", 4),
    ("traditional blues", "delta_coast", 3), ("gospel", "delta_coast", 2),
    ("harmonica", "delta_coast", 2), ("chicago blues", "delta_coast", 2),
    ("soul blues", "delta_coast", 2), ("blues", "delta_coast", 1),
    ("blues rock", "amplified_range", 3), ("blues-rock", "amplified_range", 3),
    ("hard rock", "amplified_range", 3), ("classic rock", "amplified_range", 2),
    ("guitar virtuoso", "amplified_range", 4), ("shred", "amplified_range", 4),
    ("guitar", "amplified_range", 2), ("southern rock", "amplified_range", 2),
    ("rock", "amplified_range", 1), ("stoner", "amplified_range", 2),
    ("psychedelic", "amplified_range", 1),
    ("country", "heartland", 3), ("americana", "heartland", 3),
    ("alt-country", "heartland", 3), ("bluegrass", "heartland", 4),
    ("honky tonk", "heartland", 3), ("red dirt", "heartland", 3),
    ("outlaw", "heartland", 3), ("roots", "heartland", 2),
    ("funk", "river_port", 4), ("soul", "river_port", 2),
    ("new orleans", "river_port", 5), ("brass", "river_port", 5),
    ("jam band", "river_port", 3), ("jam", "river_port", 2),
    ("r&b", "river_port", 2), ("rhythm and blues", "river_port", 2),
    ("jazz", "river_port", 3), ("groove", "river_port", 2),
    ("neo-soul", "river_port", 3),
    ("singer-songwriter", "quiet_woods", 3), ("singer songwriter", "quiet_woods", 3),
    ("folk", "quiet_woods", 3), ("indie folk", "quiet_woods", 3),
    ("acoustic", "quiet_woods", 1), ("chamber", "quiet_woods", 3),
    ("indie", "quiet_woods", 1), ("dream pop", "quiet_woods", 2),
    ("celtic", "outer_isles", 5), ("irish", "outer_isles", 5),
    ("scottish", "outer_isles", 5), ("world", "outer_isles", 2),
    ("progressive metal", "outer_isles", 5), ("metal", "outer_isles", 3),
    ("djent", "outer_isles", 5), ("pop punk", "outer_isles", 3),
    ("pop", "outer_isles", 2), ("tribute", "outer_isles", 3),
    ("cover band", "outer_isles", 3), ("a cappella", "outer_isles", 3),
]

EDGE_WEIGHT = {"road": 2.0, "river": 2.0, "bridge": 1.5, "trail": 1.0}

# ---------------------------------------------------------------- load sources
def tsv_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.reader(f, delimiter="\t") if r and not r[0].startswith("#")]
    hdr = rows[0]
    return [dict(zip(hdr, r)) for r in rows[1:]]

idx = json.loads((DATA / "recommend_index.json").read_text())

# DC9 "Why Don't We Duet?" (2024-10-08, data/history/2024.tsv) listed 17
# co-performers as Talia Segal's Supporting Acts for a single benefit-show
# pairing round; none had any other appearance in the tracked history and
# none belong on the map on their own account. Talia is the one exception --
# kept, unaffected by this list.
MAP_EXCLUDE = {
    "Alexia Gabriella", "Antoñio Villaronga", "Bev Stanton", "Christian Crowley",
    "Damien Bethel", "Erin Frisby", "Jasper Hobbs", "Juels Bland", "Lou Black",
    "Mx. Mundy", "Nina Goodman", "Rebecca Berlin", "Robzie Trulove",
    "Safety Bear", "Sanjay Arora", "Sea Griffin", "Wytold",
    # National Symphony Orchestra: same shape as the DC9 cluster above -- a
    # single incidental support credit (times_seen 1, no artists.tsv row of
    # its own), not a distinct artist worth its own settlement.
    "National Symphony Orchestra",
    # John Prine Celebration: an event/tribute credit, not an artist -- same
    # shape as an "Experience Hendrix"-style all-star tribute show. Same
    # single-incidental-credit signature as the row above.
    "John Prine Celebration",
    # A hyperlocal bar bill (Hank Dietle's Tavern) that reached the index only
    # through a potentials row already decided Pass: the headliner and its
    # support. Neither is an act the map should know about.
    "Linwood Taylor & Guy Bouchie", "Still Standing",
}
# The owner's viewer overrides (tools/map/edits/map_overrides.json): {name: {region?, size?,
# exclude?}}. Read once, here, because "exclude": true has to act before anything
# is built - it removes the name exactly as MAP_EXCLUDE does. The in-page editor
# and the map page's staleness banner both write it, so a Pass row's acts can be
# kept off the map without a code change; MAP_EXCLUDE stays for the cases worth
# a comment. region and size are applied later, after layout, where they always were.
_OV_PATH = SCRIPT_DIR / "edits" / "map_overrides.json"
_OV = json.loads(_OV_PATH.read_text()) if _OV_PATH.exists() else {}
for _nm, _o in _OV.items():
    if isinstance(_o, dict) and _o.get("exclude") and _o.get("size") == "capital":
        sys.exit(f"map_overrides.json: {_nm} is a decreed capital and excluded - pick one")
EXCLUDED = MAP_EXCLUDE | {nm for nm, ov in _OV.items() if isinstance(ov, dict) and ov.get("exclude")}

# A passed show does not put its acts on the map. An act is left off when
# the potentials list is its only source, the index records its row as a Pass,
# and no Buy / Choose / Sell row bills it - as headliner or anywhere in a Support
# cell. That holds for the support acts of a followed headliner too: the
# headliner stays on its own account, the acts billed with it need a reason of
# their own. Anything seen, followed, fast-tracked or in the legacy ledger has
# another source and is untouched.
_pot_live = [r for r in tsv_rows(DATA / "live_shows_potential.tsv")
             if (r.get("Decision") or "").strip() != "Pass"] \
            if (DATA / "live_shows_potential.tsv").exists() else []
def _on_live_bill(nm):
    low = nm.lower()
    return any((r.get("Artist") or "").strip().lower() == low
               or low in (r.get("Support") or "").lower() for r in _pot_live)
PASSED = {r["canonical"] for r in idx["records"]
          if r.get("sources") == ["potential"] and r.get("decision") == "Pass"
          and r["canonical"] not in EXCLUDED and not _on_live_bill(r["canonical"])}
if PASSED:
    print(f"passed shows: {len(PASSED)} act(s) left off the map: " + ", ".join(sorted(PASSED)))
OFF_MAP = EXCLUDED | PASSED
records = {r["canonical"]: r for r in idx["records"] if r["canonical"] not in OFF_MAP}
variants = {k: idx["records"][v]["canonical"] if isinstance(v, int) else v
            for k, v in idx["variants"].items()}
# variants maps lower-name -> record id; normalize to canonical
id2canon = {r["id"]: r["canonical"] for r in idx["records"] if r["canonical"] not in OFF_MAP}
variants = {k: id2canon[v] for k, v in idx["variants"].items() if v in id2canon}

# data/recommend_aliases.tsv feeds the index's variants when CI regenerates it; reading it
# here too means a freshly added alias resolves on the very next build instead of waiting
# for the index workflow (the legacy ledger's "Elvis Costello" -> "... & The Imposters").
for _ar in tsv_rows(DATA / "recommend_aliases.tsv") if (DATA / "recommend_aliases.tsv").exists() else []:
    _al, _cn = (_ar.get("Alias") or "").strip(), (_ar.get("Canonical") or "").strip()
    _hit = variants.get(_cn.lower()) or (_cn if _cn in records else None)
    if _al and _hit:
        variants.setdefault(_al.lower(), _hit)
        variants.setdefault(re.sub(r"[^\w\s]", "", _al).lower(), _hit)

def resolve(name):
    if not name:
        return None
    n = re.sub(r"\s+", " ", name.strip())
    cands = [n]
    m = re.match(r"^(.*),\s*(The|Los|Las)$", n, re.I)   # "Lone Bellow, The"
    if m:
        cands.append(f"{m.group(2)} {m.group(1)}")
    if " & " in n:                                       # "John Primer & The ..."
        cands.append(n.split(" & ")[0])
    for c in cands:
        hit = variants.get(c.lower()) or (c if c in records else None)
        if not hit:  # variants store some names with punctuation stripped
            hit = variants.get(re.sub(r"[^\w\s]", "", c).lower())
        if hit:
            return hit
    return None

spot = json.loads((DATA / "artist_spotify.json").read_text())
def lastfm(entry):
    lf = entry.get("lastfm")
    if isinstance(lf, str):
        try:
            lf = ast.literal_eval(lf)
        except Exception:
            lf = {}
    return lf or {}

# artists.tsv authoritative seen/VIP; most_recent for the faded flag
seen_meta = {}
for r in tsv_rows(DATA / "artists.tsv"):
    c = resolve(r["Artist"])
    if c:
        seen_meta[c] = {
            "times_seen": int(r.get("Times Seen") or 0),
            "vip": int(r.get("VIP Count") or 0),
            "most_recent": r.get("Most Recent Seen") or r.get("First Seen") or "",
            "first": r.get("First Seen") or "",
        }

# Map labels. data/artist_display.tsv (Canonical | Medium | Short) is shared with
# the festival posters; the map takes Short, falls back to Medium, and emits a
# label only when it differs from the canonical, so the JSON stays sparse. The
# canonical name is what every other field, the plate readout, the finder and
# the artist card use - the label is a rendering concern of the canvas alone.
DISPLAY = {}
_disp_path = DATA / "artist_display.tsv"
if _disp_path.exists():
    for r in tsv_rows(_disp_path):
        c = resolve(r.get("Canonical")) or (r.get("Canonical") or "").strip()
        lab = (r.get("Short") or r.get("Medium") or "").strip()
        if c and lab and lab != c:
            DISPLAY[c] = lab

# history TSVs credit seen-time to indexed artists that artists.tsv never rowed
# (support slots, co-headline cells); artists.tsv remains authoritative when present.
def _hist_tokens(cell):
    for tok in re.split(r"[;/]", cell or ""):
        tok = tok.strip()
        if not tok or tok == "-":
            continue
        if resolve(tok):
            yield tok; continue
        parts = [p.strip() for p in re.split(r"\s+&\s+|\s+and\s+", tok) if p.strip()]
        if len(parts) > 1 and all(resolve(p) for p in parts):
            yield from parts
        else:
            yield tok

# bills: (date, headliner) for every support credit, so a support-only settlement's
# source line can say whose bill it was, not just that there was one.
# The attended rows of live_shows_current.tsv count the same way: a bill is settled when
# the status flips, so a new opener does not wait for the playlist/photo curation that
# gates the rollover into history/ (a show is in one file or the other, never both).
# Rows still upcoming are never read - an announced opener who falls through must not
# become a phantom settlement. current names the column "Supporting Artist".
def _attended_rows():
    for _hp in sorted((DATA / "history").glob("*.tsv")):
        for _hr in tsv_rows(_hp):
            yield _hr, _hr.get("Supporting Acts")
    for _hr in tsv_rows(DATA / "live_shows_current.tsv"):
        if (_hr.get("Status") or "").strip().lower() == "attended":
            yield _hr, _hr.get("Supporting Artist")
_hist_seen = defaultdict(lambda: {"n": 0, "first": "", "last": "", "bills": []})
for _hr, _sup in _attended_rows():
    _hd = (_hr.get("Show Date") or "")[:10]
    _head = (_hr.get("Artist") or "").strip()
    for _cell, _support in ((_hr.get("Artist"), False), (_sup, True)):
        for _tok in _hist_tokens(_cell):
            _c = resolve(_tok)
            if _c:
                _hist_seen[_c]["n"] += 1
                _hist_seen[_c]["last"] = max(_hist_seen[_c]["last"], _hd)
                _hist_seen[_c]["first"] = min(_hist_seen[_c]["first"] or _hd, _hd)
                if _support and _head:
                    _hist_seen[_c]["bills"].append((_hd, _head))
for _c, _hv in _hist_seen.items():
    if _c not in seen_meta:
        seen_meta[_c] = {"times_seen": _hv["n"], "vip": 0, "first": _hv["first"],
                         "most_recent": _hv["last"], "via_history": True, "bills": _hv["bills"]}

# ---- the legacy ledger: shows from before the history TSVs begin (issue 468) ----
# data/legacy_shows.tsv: one row per act per show, lifted once from the setlist.fm
# attendance cache. Domain content with the map as its first consumer; it never touches
# artists.tsv, the history TSVs or the recommendation index. Each row adds one to the act's times_seen and can only
# raise most_recent (every row predates the history, so it never does). An act the
# index does not know gets a record here, status "legacy", with no tags and no tier -
# region then comes from its pin (a pin inside a polygon decides) or, unpinned, from
# the neighbour vote and the outer-isles fallback like any other tagless record. Rows
# that share a date and a venue were one bill and become river edges below.
_lg_path = DATA / "legacy_shows.tsv"
LEGACY = {}        # canonical -> {"n", "first", "last"}
LEGACY_BILLS = []  # [(date, venue, canonical)] for the bill edges
if _lg_path.exists():
    _lg_next_id = max(r["id"] for r in records.values()) + 1   # ids past the index's, like discovered_adds
    for _r in tsv_rows(_lg_path):
        _nm = (_r.get("Artist") or "").strip()
        _d = (_r.get("Show Date") or "")[:10]
        if not _nm or not _d:
            continue
        _c = resolve(_nm)
        if not _c:
            records[_nm] = {"id": _lg_next_id, "canonical": _nm, "status": "legacy", "sources": ["legacy"], "tier": None}
            _lg_next_id += 1
            variants[_nm.lower()] = _nm
            _c = _nm
        _l = LEGACY.setdefault(_c, {"n": 0, "first": _d, "last": _d})
        _l["n"] += 1; _l["first"] = min(_l["first"], _d); _l["last"] = max(_l["last"], _d)
        _m = seen_meta.setdefault(_c, {"times_seen": 0, "vip": 0, "most_recent": ""})
        _m["times_seen"] = _m.get("times_seen", 0) + 1
        _m["most_recent"] = max(_m.get("most_recent", ""), _d)
        LEGACY_BILLS.append((_d, (_r.get("Venue") or "").strip(), _c))

# audit dedupe: merges and co-bill suppressions
MERGES = {   # absorbed -> survivor (survivor inherits seen history)
    "Daniel Donato's Cosmic Country": "Daniel Donato",
    "Gillian Welch & David Rawlings": "Gillian Welch",
    "Victor Wooten & The Wooten Brothers": "Victor Wooten",
    "Allman Betts Family Revival: A Decade of Revival": "The Allman Betts Band",
    "John Primer & The Real Deal Blues Band": "John Primer",
    # Winston Mitchell is the mandolin half of the Larry Keel Duo (the same
    # Sevareid House bill listed him as support); one act, one settlement.
    "Winston Mitchell": "Larry Keel Duo",
    # Warren Haynes leads Gov't Mule; his solo work does not get a settlement of
    # its own on the map, and the band's settlement carries his follow.
    "Warren Haynes": "Gov't Mule",
}
SUPPRESSED_CREDIT = {   # co-bill -> principals; each principal gains the co-bill's seen count
    "Samantha Fish & Jesse Dayton": ["Samantha Fish", "Jesse Dayton"],
    "Blood Brothers": ["Mike Zito", "Albert Castiglia"],
    # Same shape as the two rows above: a co-bill credit where both principals
    # also exist independently on the map (Tab Benoit and Anders Osborne each
    # have their own settlement, seen history, and pin).
    "Tab Benoit & Anders Osborne": ["Tab Benoit", "Anders Osborne"],
    "SatchVai Band": ["Joe Satriani", "Steve Vai"],
    # Together for the Holidays (2026-12-15): GA-20 played the first set, Sue
    # Foley the second. Both have a settlement and a pin of their own.
    "Sue Foley & GA-20": ["Sue Foley", "GA-20"],
}
def _fold_seen(dst, src_meta):
    m_ = seen_meta.setdefault(dst, {"times_seen": 0, "vip": 0, "most_recent": ""})
    m_["times_seen"] = m_.get("times_seen", 0) + src_meta.get("times_seen", 0)
    m_["vip"] = m_.get("vip", 0) + src_meta.get("vip", 0)
    m_["most_recent"] = max(m_.get("most_recent", ""), src_meta.get("most_recent", ""))
    _firsts = [f for f in (m_.get("first", ""), src_meta.get("first", "")) if f]
    if _firsts:
        m_["first"] = min(_firsts)
for _gone, _keep in MERGES.items():
    if _gone not in records:
        continue
    if _keep not in records:
        # The survivor is off the roster (a pruned potentials row, a lapsed follow).
        # Folding into it would remove the absorbed name from the map with nothing
        # to show for it, so the absorbed name stands on its own until the survivor
        # returns.
        print(f"merge skipped: {_gone} -> {_keep} is not on the roster; "
              f"{_gone} stays a settlement of its own", file=sys.stderr)
        continue
    _fold_seen(_keep, seen_meta.get(_gone, {}))
    if _gone in LEGACY:   # the ledger credit follows the seen history to the survivor
        _lk = LEGACY.setdefault(_keep, {"n": 0, "first": LEGACY[_gone]["first"], "last": LEGACY[_gone]["last"]})
        _lk["n"] += LEGACY[_gone]["n"]; _lk["first"] = min(_lk["first"], LEGACY[_gone]["first"]); _lk["last"] = max(_lk["last"], LEGACY[_gone]["last"])
        del LEGACY[_gone]
    records[_keep]["sources"] = sorted(set(records[_keep].get("sources", []))
                                       | set(records[_gone].get("sources", [])))
    records.pop(_gone); seen_meta.pop(_gone, None)
# A principal whose artists.tsv row names the co-bill in Via has already been
# credited with that show in its own Times Seen; folding again would count it twice.
_via_of = {resolve(r["Artist"]): resolve((r.get("Via") or "").strip())
           for r in tsv_rows(DATA / "artists.tsv") if (r.get("Via") or "").strip()}
for _gone, _kin in SUPPRESSED_CREDIT.items():
    if _gone in records:
        for _k in _kin:
            if _k in records and _via_of.get(_k) != _gone:
                _fold_seen(_k, seen_meta.get(_gone, {}))
        records.pop(_gone); seen_meta.pop(_gone, None)

# ---- on the rise: the latest show year, per act (the map's region and continent cards) ----
# RISE_YEAR is the year of the most recent attended show. YEAR_SEEN counts that year's
# bill credits per settlement: a merged name credits its survivor and a suppressed
# co-bill credits its principals, the same folds as above. YEAR_VIP counts the VIP
# nights among them, headliner only, read from the VIP flag of an attended current row
# or a "VIP" mention in a history row's notes (history rows carry no VIP column).
_att_rows = [((_hr.get("Show Date") or "")[:10], _hr, _sup) for _hr, _sup in _attended_rows()]
RISE_YEAR = max((_d[:4] for _d, _, _ in _att_rows if _d[:4].isdigit()), default="")
YEAR_SEEN, YEAR_VIP = defaultdict(int), defaultdict(int)
def _rise_targets(tok):
    c = resolve(tok)
    if not c:
        return []
    c = MERGES.get(c, c)
    return SUPPRESSED_CREDIT.get(c, [c])
for _d, _hr, _sup in _att_rows:
    if not RISE_YEAR or _d[:4] != RISE_YEAR:
        continue
    _vip_night = ((_hr.get("VIP") or "").strip().upper() == "Y"
                  or "VIP" in (_hr.get("Notes / Memories") or ""))
    for _cell, _support in ((_hr.get("Artist"), False), (_sup, True)):
        for _tok in _hist_tokens(_cell):
            for _c in _rise_targets(_tok):
                YEAR_SEEN[_c] += 1
                if _vip_night and not _support:
                    YEAR_VIP[_c] += 1

# ---------------------------------------------------------------- edges
edges = {}  # frozenset({a,b}) -> class (strongest wins: road/river > bridge > trail)
RANK = {"road": 3, "river": 3, "bridge": 2, "trail": 1}
def add_edge(a, b, cls):
    if not a or not b or a == b:
        return
    key = frozenset((a, b))
    if key not in edges or RANK[cls] > RANK[edges[key]]:
        edges[key] = cls

# trails: lastfm similar
for name, entry in spot.items():
    a = resolve(name)
    if not a:
        continue
    for s in lastfm(entry).get("similar", []):
        add_edge(a, resolve(s), "trail")

# roads: related_acts + Via
for r in tsv_rows(DATA / "related_acts.tsv"):
    add_edge(resolve(r.get("Artist A")), resolve(r.get("Artist B")), "road")
for r in tsv_rows(DATA / "artists.tsv"):
    via = (r.get("Via") or "").strip()
    if via and not via.lower().startswith("fka"):
        add_edge(resolve(r["Artist"]), resolve(via), "road")

# rivers: bill edges (attended history + current)
def bill_edges(headliner, support):
    h = resolve(headliner)
    for s in re.split(r"\s*/\s*", support or ""):
        add_edge(h, resolve(s), "river")

for p in sorted((DATA / "history").glob("*.tsv")):
    for r in tsv_rows(p):
        bill_edges(r.get("Artist"), r.get("Supporting Acts"))
for r in tsv_rows(DATA / "live_shows_current.tsv"):
    bill_edges(r.get("Artist"), r.get("Supporting Artist"))
# legacy ledger: acts on the same date at the same venue shared a bill
_lg_by_show = defaultdict(list)
for _d, _v, _c in LEGACY_BILLS:
    _lg_by_show[(_d, _v)].append(_c)
for _acts in _lg_by_show.values():
    for _i in range(len(_acts)):
        for _j in range(_i + 1, len(_acts)):
            add_edge(_acts[_i], _acts[_j], "river")

# bridges: sidemen recurring across >=2 headliners
side = defaultdict(set)
for r in tsv_rows(DATA / "seen_with.tsv"):
    h = resolve(r.get("Headliner"))
    if h:
        side[r.get("Seen With")].add(h)
for hs in side.values():
    hs = sorted(hs)
    if len(hs) >= 2:
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                add_edge(hs[i], hs[j], "bridge")

# ---------------------------------------------------------------- graph + regions
G = nx.Graph()
for c in records:
    G.add_node(c)
for key, cls in edges.items():
    a, b = tuple(key)
    G.add_edge(a, b, cls=cls, weight=EDGE_WEIGHT[cls])

def tag_region(canon):
    entry = spot.get(canon)
    if not entry:
        return None
    tags = [t.lower() for t in lastfm(entry).get("tags", [])]
    score = Counter()
    for tag in tags:
        for kw, reg, w in TAG_VOTES:
            if kw in tag:
                score[reg] += w
    return score.most_common(1)[0][0] if score else None

CURATED_REGIONS = {"slide_foothills"}

FORCED_REGION = {
    "Danny Burns": "outer_isles",
    "Angelique Francis": "river_port",
    "Beth Hart": "amplified_range",
    "Miko Marks": "delta_coast",
    "Beck": "amplified_range",
    "Taj Mahal": "delta_coast",
    "TajMo: The Taj Mahal & Keb' Mo' Band": "delta_coast",
    "Taj Farrant": "amplified_range",
    "Moby": "outer_isles",        # on Pop Rock; his one edge (the 2002 Bowie bill) would vote him ashore
    "Buffalo Nichols": "delta_coast",
    "Southern Avenue": "delta_coast",
    "Ruthie Foster": "delta_coast",
    # The Steel Foothills: slide, lap steel, and sacred steel players.
    "Larkin Poe": "slide_foothills",
    "Ghalia Volt": "slide_foothills",
    "Mike Zito": "slide_foothills",
    "Robert Randolph": "slide_foothills",
    "Ariel Posen": "slide_foothills",
    "Sonny Landreth": "slide_foothills",
    "Selwyn Birchwood": "slide_foothills",
    "The Bros. Landreth": "slide_foothills",
    "Joey Landreth": "slide_foothills",
    "Warren Haynes": "slide_foothills",
    "North Mississippi Allstars": "slide_foothills",
    "Tedeschi Trucks Band": "slide_foothills",
}

region_of = {c: FORCED_REGION.get(c) or tag_region(c) for c in records}
# neighbor-vote passes for the untagged
for _ in range(3):
    for c in records:
        if region_of.get(c):
            continue
        votes = Counter(region_of[n] for n in G.neighbors(c)
                        if region_of.get(n) and region_of[n] not in CURATED_REGIONS)
        if votes:
            region_of[c] = votes.most_common(1)[0][0]
for c in records:  # stragglers: isolated unknowns drift to the Isles
    if not region_of.get(c):
        region_of[c] = "outer_isles" if G.degree(c) == 0 else "heartland"

# ---------------------------------------------------------------- districts
random.seed(RNG_SEED)
districts = {}          # district id -> {region, members, suggested_name}
district_of = {}
for reg in REGIONS:
    members = [c for c in records if region_of[c] == reg]
    sub = G.subgraph(members)
    comms = [set(cm) for cm in nx.community.greedy_modularity_communities(sub, weight="weight")] \
            if sub.number_of_edges() else []
    comms = [cm for cm in comms if len(cm) >= 2]
    placed = set()
    for i, cm in enumerate(sorted(comms, key=len, reverse=True), 1):
        did = f"{reg}:d{i}"
        # name the district after its best-connected member's last word
        seat = max(cm, key=lambda c: sub.degree(c))
        seatword = re.sub(r"[^A-Za-z]", "", seat.split()[-1]) or "Crossroads"
        sfx = REGIONS[reg]["toponym_suffixes"][i % len(REGIONS[reg]["toponym_suffixes"])]
        districts[did] = {"region": reg, "members": sorted(cm),
                          "seat": seat, "suggested_name": f"{seatword} {sfx}"}
        for c in cm:
            district_of[c] = did
        placed |= cm
    outs = f"{reg}:outskirts"
    rest = sorted(set(members) - placed)
    if rest:
        districts[outs] = {"region": reg, "members": rest, "seat": None,
                           "suggested_name": REGIONS[reg]["label"] + " Outskirts"}
        for c in rest:
            district_of[c] = outs


# ---------------------------------------------------------------- settlements
LEGENDS = {
    "John Hiatt", "Cowboy Junkies", "Willie Nelson", "Bob Dylan",   # of the Heartland
    "Mavis Staples",                                          # of Second Line
    "Bonnie Raitt",                                           # of the Woods
    "Keb' Mo'", "Kim Wilson",                                 # of the Delta (Kim Wilson at the head of Harp Run)
    "Walter Trout", "Steve Miller Band",                      # of the Amplified Range
    "Tommy Castro & the Painkillers", "Jimmie Vaughan", "Robert Cray Band",
    "Taj Mahal", "John Primer", "Chris Smither",              # of the Delta (Legends Island)
    "Lyle Lovett", "Los Lobos", "Emmylou Harris",             # of the Heartland
    "George Clinton & Parliament-Funkadelic",                 # of Second Line
    "Mitch Ryder", "Joan Jett & The Blackhearts",             # of the Amplified Range
    "Billy Gibbons",                                          # the lineup, not the brand
}

TIER_SCORE = {"Strong": 3, "Medium-Strong": 2, "Medium": 1, "Lower": 0.5, "Legacy": 2}

# Purchases: owned music grows a settlement, so a collected-but-rarely-seen
# act is not sized on attendance alone. The count comes from scripts/purchases.py - the
# same reading, de-duplication, signed bonus and share() curve the affinity score uses.
# The share answers "did I buy from this artist?" first: one purchase, track or album,
# earns 0.7 of it, and each further one a small step more. Scaled by OWN_MAX, a first
# purchase is worth +2.1 and a deep collection approaches but never reaches +3 - one
# show seen - so owning music cannot outweigh the shows. It never founds a settlement
# and never lifts an unseen act out of waystation - size_tier checks times_seen first.
# It never makes a city or a capital either: those two ranks are decided on
# shows_score(), the score without purchases, so a town stays a town however much of
# its music is owned. A city is earned at shows or decreed in map_overrides.json.
OWN_MAX = 3.0
sys.path.insert(0, str(ROOT / "scripts"))
from purchases import load_purchases, share, weigh  # noqa: E402
OWNED, _ = weigh(load_purchases(str(ROOT)), resolve)

def shows_score(c):
    m = seen_meta.get(c, {})
    r = records[c]
    return (3 * min(m.get("times_seen", 0), 8)
            + 2 * m.get("vip", 0)
            + TIER_SCORE.get(r.get("tier"), 0))

def score(c):
    return shows_score(c) + OWN_MAX * share(OWNED.get(c, {}).get("weight", 0.0))

# Outer Isles used to rebuild its districts as hand-numbered "peg crews" -
# genre-family buckets (isle_family), PEG_CREW relabeling, CURATED_ISLES
# per-crew island art - a parallel subsystem that existed only because early
# members were too taste-graph-sparse for normal community detection. It
# didn't scale: the auto-chunking's fixed crew capacity overflowed as the
# roster grew. Every named island (Innis Craic, Pop Rock, etc.) is just a
# label position in labels.json -> islands - the same mechanism already used
# for Funk Atoll, Reggae Isle, and Legends Island on the mainland, with no
# per-artist membership tracking. Outer Isles now gets the same community-
# detection districts as every other region (built by the main loop above);
# nothing region-specific happens here.

# The capital is otherwise the region's highest-scoring seen act, which means a
# strong settlement moving in can take the seat on arrival - Vanessa Collier's
# score outranked Trombone Shorty's the day she crossed into Secondline. A
# decree holds the seat: "size": "capital" in map_overrides.json names the
# capital AND caps everyone else in that region at city, so the seat cannot be
# taken on score. DECREED ({region: name}) is derived from the file once region
# overrides have been applied, further down; undecreed regions stay computed.
DECREED = {}

def size_tier(c, s, regional_max):
    m = seen_meta.get(c, {})
    reg = region_of[c]
    if reg in DECREED:
        if c == DECREED[reg]:
            return "capital"
        regional_max = float("inf")  # nobody else in this region auto-promotes
    if m.get("times_seen", 0) == 0:
        return "waystation"
    # city and capital are earned at shows: regional_max and this test both use the
    # score without purchases. Purchases can still carry a settlement up to town.
    earned = shows_score(c)
    if earned >= regional_max and earned >= 12:
        return "capital"
    if earned >= 12: return "city"
    if s >= 6:  return "town"
    if s >= 3.5: return "village"
    return "hamlet"

def faded(c):
    if c in RUINS:   # a ruin draws as a ruin; faded would stack a second style on it
        return False
    mr = seen_meta.get(c, {}).get("most_recent", "")
    return bool(mr) and mr < "2019-01-01"

# ---------------------------------------------------------------- layout
def ellipse_fit(pos, anchor, rx, ry, pad=0.88):
    xs = [p[0] for p in pos.values()] or [0]; ys = [p[1] for p in pos.values()] or [0]
    cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
    span = max(max(xs)-min(xs), 1e-6), max(max(ys)-min(ys), 1e-6)
    out = {}
    for n, (x, y) in pos.items():
        u, v = (x-cx)/span[0]*2, (y-cy)/span[1]*2   # -1..1
        r = math.hypot(u, v)
        if r > 1: u, v = u/r, v/r
        out[n] = (anchor[0] + u*rx*pad, anchor[1] + v*ry*pad)
    return out

# analytic land test mirroring emit_heightmap's silhouette - keep the two in sync
SIL_AXIS = math.radians(-38); SIL_HEEL = (645, 325)
_su, _sv = (math.cos(SIL_AXIS), math.sin(SIL_AXIS)), (-math.sin(SIL_AXIS), math.cos(SIL_AXIS))
def _on_axis(t, off=0.0):
    return (SIL_HEEL[0] + _su[0] * t + _sv[0] * off, SIL_HEEL[1] + _su[1] * t + _sv[1] * off)
def _seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy or 1e-9
    t = max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))
_SIL_DISCS = [(_on_axis(-105), 168), (_on_axis(-205), 126), (_on_axis(-318), 196), ((598, 492), 138)]
def land_field(x, y):
    v = 0.0
    v = max(v, min(1, (1 - _seg_dist((x, y), SIL_HEEL, _on_axis(175)) / 88) * 4.0))
    v = max(v, min(1, (1 - _seg_dist((x, y), _on_axis(120), _on_axis(292)) / 58) * 4.0))
    for (cx_, cy_), r_ in _SIL_DISCS:
        v = max(v, min(1, (1 - math.hypot(x - cx_, y - cy_) / r_) * 5.5))
    return max(v, 0.0)
def clamp_to_land(x, y, toward, thresh=0.78):
    if land_field(x, y) >= thresh:
        return (x, y)
    tx, ty = toward
    lo, hi = 0.0, 1.0
    for _ in range(22):
        mid = (lo + hi) / 2
        mx, my = x + (tx - x) * mid, y + (ty - y) * mid
        if land_field(mx, my) >= thresh: hi = mid
        else: lo = mid
    return (x + (tx - x) * hi, y + (ty - y) * hi)

# per-region layout temperament: heartland spreads loose, others cluster
REGION_SPREAD = {"heartland": 2.1, "delta_coast": 1.3}
OUTSKIRT_ARC = {"delta_coast": (math.radians(25), math.radians(155)),
                "river_port": (math.radians(195), math.radians(345))}

xy = {}
for reg, spec in REGIONS.items():
    members = [c for c in records if region_of[c] == reg]
    if not members:
        continue
    # quotient layout: springs position the districts, members ring their district
    dids = sorted({district_of[m] for m in members})
    Q = nx.Graph(); Q.add_nodes_from(dids)
    for u, v, dat in G.subgraph(members).edges(data=True):
        du, dv = district_of[u], district_of[v]
        if du != dv:
            w = Q[du][dv]["weight"] + dat["weight"] if Q.has_edge(du, dv) else dat["weight"]
            Q.add_edge(du, dv, weight=w)
    dpos = nx.spring_layout(Q, weight="weight", seed=RNG_SEED,
                            k=1.4 / max(math.sqrt(len(dids)), 1))
    if reg == "amplified_range":
        # districts string along the ridge: ordered by their spring x, seated on
        # alternating flanks of the axis at varied shoulder heights
        ordered = sorted((d_ for d_ in dids if not d_.endswith(":outskirts")),
                         key=lambda d_: dpos[d_][0])
        centers = {}
        for oi, d_ in enumerate(ordered):
            t_ = -42 + (250 / max(len(ordered) - 1, 1)) * oi
            side_ = 1 if oi % 2 else -1
            off_ = side_ * (17 + 8 * (oi % 3))
            centers[d_] = _on_axis(t_, off_)
        for d_ in dids:
            if d_.endswith(":outskirts"):
                centers[d_] = _on_axis(100)
    else:
        centers = ellipse_fit(dpos, spec["anchor"], spec["rx"] * 0.82, spec["ry"] * 0.8)
    for d_ in dids:
        mem = sorted(m for m in members if district_of[m] == d_)
        cxd, cyd = centers[d_]
        if d_.endswith(":outskirts") and reg == "amplified_range":
            # ridge frontier: cabins strung up the neck with cross-axis jitter
            jr = random.Random(f"{RNG_SEED}:ridge")
            for j, m in enumerate(mem):
                t_ = -50 + ((j * 0.61803) % 1.0) * 320
                off_ = (jr.random() - 0.5) * 56
                xy[m] = clamp_to_land(*_on_axis(t_, off_), toward=_on_axis(t_ * 0.6))
            continue
        if d_.endswith(":outskirts"):
            # frontier scatter along the region rim (arc-limited where the sea presses)
            a0, a1 = OUTSKIRT_ARC.get(reg, (0, 2 * math.pi))
            for j, m in enumerate(mem):
                ang = a0 + ((j * 0.61803) % 1.0) * (a1 - a0)
                px_ = spec["anchor"][0] + math.cos(ang) * spec["rx"] * 0.9
                py_ = spec["anchor"][1] + math.sin(ang) * spec["ry"] * 0.9
                xy[m] = clamp_to_land(px_, py_, spec["anchor"])
            continue
        spread = REGION_SPREAD.get(reg, 1.0)
        ring = (6 + 3.4 * math.sqrt(len(mem))) * spread
        jrng = random.Random(f"{RNG_SEED}:{d_}")
        for j, m in enumerate(mem):
            ang = j * 2.399963
            rr = ring * math.sqrt((j + 0.5) / len(mem)) * (0.8 + 0.4 * jrng.random())
            xy[m] = clamp_to_land(cxd + rr * math.cos(ang), cyd + rr * math.sin(ang), (cxd, cyd))
    continue

# ---- canonical pins and hand pins (tools/map/edits/pins.json wins last) ----
CANON_PINS = {                                # first pin moves the whole district
    "Larkin Poe": (608, 373),                 # east shore of the source lake
    "The Lone Bellow": (562, 366),            # west shore of the source lake
    "Shemekia Copeland": (296, 662),           # delta capital on the measured coast
}
INDIV_PINS = {                                # hand seats, moved alone, never clamped
    "Trombone Shorty & Orleans Avenue": (654, 556),   # Big Muddy's east bank
    "Jon Batiste": (590, 572),                # the Parade's east bank
    "Amythyst Kiah": (238, 596),              # southwest along the tidewater
    "The Wood Brothers": (422, 452),          # heartland side of the woods border
    "Oliver Wood": (430, 426),                # woods side, within sight of the band
    "Alabama Shakes": (631, 318),             # range heel, toward the Foothills
    "Sue Foley": (615, 334),                  # likewise
    "Barenaked Ladies": (703, 204),           # the neck's northwest shore
}
LAKESIDE = [(430, 246), (358, 318)]           # each shoulder lake gets a district

_shifted = set()
def shift_district(name, target):
    """First pin in a district moves the whole crew; later pins move only the name."""
    if name not in xy:
        return
    did = district_of.get(name)
    if did in _shifted or did not in districts:
        xy[name] = target
        return
    dx_, dy_ = target[0] - xy[name][0], target[1] - xy[name][1]
    for m in districts[did]["members"]:
        if m in xy:
            xy[m] = (xy[m][0] + dx_, xy[m][1] + dy_)
    _shifted.add(did)

for nm, tgt in CANON_PINS.items():
    shift_district(nm, tgt)
for nm, tgt in INDIV_PINS.items():
    if nm in xy:
        xy[nm] = tgt

WATERFRONT = set(CANON_PINS) | set(INDIV_PINS)

# the two largest non-capital Quiet Woods districts take the shoulder-lake shores
woods_ds = sorted((d_ for d_, dd in districts.items()
                   if dd["region"] == "quiet_woods" and not d_.endswith(":outskirts")
                   and "The Lone Bellow" not in dd["members"]),
                  key=lambda d_: -len(districts[d_]["members"]))[:2]
for d_, (lx_, ly_) in zip(woods_ds, LAKESIDE):
    seat_ = districts[d_]["seat"]
    shift_district(seat_, (lx_ + 40, ly_ + 24))
    WATERFRONT.add(seat_)


# final land pass: district shifts may have carried mates seaward
for c in records:
    if region_of[c] == "outer_isles" or c not in xy or c in WATERFRONT:
        continue
    tw = REGIONS[region_of[c]]["anchor"]
    xy[c] = clamp_to_land(xy[c][0], xy[c][1], tw)

# hazard pass: keep everyone off the carved water (rivers, harbor, lakes)
_ww = {w["id"]: w for w in WATERWAYS}
_riv_segs = []
for wid, ext in (("the_bigmuddy", (648, 665)), ("the_parade", (636, 618)), ("slowhand_creek", None)):
    pts = [tuple(p) for p in _ww[wid]["points"]] + ([ext] if ext else [])
    _riv_segs += list(zip(pts, pts[1:]))
# lake radii, map units - the hazard pass keeps marks off them and the page keeps labels off them
LAKE_R = {"the_forest_lake": 20, "the_knob_lakes": 14, "the_shoulder_lakes": 34}
_lakes = [(tuple(p), LAKE_R[wid]) for wid in LAKE_R for p in _ww[wid]["points"]]
_HARBOR = ((642, 592), 62)

def hazard_push(x, y):
    best_d, push = 1e9, None
    for a_, b_ in _riv_segs:
        d_ = _seg_dist((x, y), a_, b_)
        if d_ < best_d:
            vx_, vy_ = b_[0] - a_[0], b_[1] - a_[1]; L2 = vx_ * vx_ + vy_ * vy_ or 1e-9
            t_ = max(0, min(1, ((x - a_[0]) * vx_ + (y - a_[1]) * vy_) / L2))
            nx_, ny_ = x - (a_[0] + t_ * vx_), y - (a_[1] + t_ * vy_)
            best_d, push = d_, (nx_, ny_, 15)
    for (lc, lr) in _lakes + [_HARBOR]:
        d_ = math.hypot(x - lc[0], y - lc[1])
        if d_ - lr < best_d:
            best_d, push = d_ - lr, (x - lc[0], y - lc[1], lr + 12)
    if push is None or best_d >= 13:
        return (x, y)
    nx_, ny_, want = push
    n_ = math.hypot(nx_, ny_) or 1
    return (x + nx_ / n_ * (want - best_d), y + ny_ / n_ * (want - best_d))

for c in records:
    if region_of[c] == "outer_isles" or c not in xy or c in WATERFRONT:
        continue
    hx, hy = hazard_push(*xy[c])
    if (hx, hy) != xy[c]:
        xy[c] = clamp_to_land(hx, hy, REGIONS[region_of[c]]["anchor"])

# breathing space: relax overlapping settlement marks apart
IMMOVABLE = WATERFRONT | {"Tedeschi Trucks Band", "Sonny Landreth"}
def mark_r(c):
    return min(2.6 + score(c) / 5.5, 6.5)
mainland = [c for c in records if region_of[c] != "outer_isles" and c in xy]
def tidy():
    for c in mainland:
        if c in IMMOVABLE:
            continue
        hx, hy = hazard_push(*clamp_to_land(xy[c][0], xy[c][1], REGIONS[region_of[c]]["anchor"]))
        xy[c] = (hx, hy)
def relax(rounds):
    for _pass in range(rounds):
        moved = False
        for i in range(len(mainland)):
            a_ = mainland[i]; ax_, ay_ = xy[a_]
            for j in range(i + 1, len(mainland)):
                b_ = mainland[j]
                d_ = math.hypot(xy[b_][0] - ax_, xy[b_][1] - ay_)
                need = mark_r(a_) + mark_r(b_) + 4.5
                if d_ >= need or d_ == 0:
                    continue
                push = (need - d_) / 2
                nx_, ny_ = (xy[b_][0] - ax_) / d_, (xy[b_][1] - ay_) / d_
                if a_ not in IMMOVABLE:
                    xy[a_] = (xy[a_][0] - nx_ * push, xy[a_][1] - ny_ * push)
                    ax_, ay_ = xy[a_]
                if b_ not in IMMOVABLE:
                    xy[b_] = (xy[b_][0] + nx_ * push, xy[b_][1] + ny_ * push)
                moved = True
        if not moved:
            break
tidy(); relax(24); tidy(); relax(18); tidy()

# ---- arrivals: discovered settlements and fast-track towns, staged for hand placement ----
SIZE_OVERRIDE = {}
UNPLACED = set()
def staging_ring(members, sx_, sy_):
    for j, m in enumerate(members):
        ang = j * 2.399963
        rr = (4 + 1.15 * math.sqrt(len(members))) * math.sqrt((j + 0.5) / len(members))
        xy[m] = (sx_ + rr * math.cos(ang), sy_ + rr * math.sin(ang))

disc_path = SCRIPT_DIR / "edits" / "discovered_adds.json"
if disc_path.exists():
    adds = json.loads(disc_path.read_text())
    next_id = max(r["id"] for r in records.values()) + 1
    by_reg = defaultdict(list)
    for a_ in adds:
        nm, reg_, sz = a_["name"], a_["region"], a_["size"]
        if nm in records or nm in OFF_MAP:   # an exclusion or a passed show beats a discovered add
            continue
        records[nm] = {"id": next_id, "canonical": nm, "status": "seen-support",
                       "tier": None, "sources": ["seen-support"]}
        next_id += 1
        seen_meta[nm] = {"times_seen": 1}
        region_of[nm] = reg_
        SIZE_OVERRIDE[nm] = sz
        UNPLACED.add(nm)
        by_reg[reg_].append(nm)
    # islanders arrive on their own anchorage; mainlanders stage inside their region
    if by_reg.get("outer_isles"):
        did = "outer_isles:arrivals"
        mem = sorted(by_reg.pop("outer_isles"))
        districts[did] = {"region": "outer_isles", "members": mem,
                          "seat": mem[0], "suggested_name": "Arrivals Anchorage"}
        for m in mem:
            district_of[m] = did
        staging_ring(mem, 925, 95)
    for reg_, mem in by_reg.items():
        spec_ = REGIONS[reg_]
        sx_, sy_ = clamp_to_land(spec_["anchor"][0] + spec_["rx"] * 0.45,
                                 spec_["anchor"][1] - spec_["ry"] * 0.45, spec_["anchor"])
        staging_ring(sorted(mem), sx_, sy_)
        for m in mem:
            district_of[m] = f"{reg_}:arrivals"

# every unpinned never-seen mainlander stages with the arrivals for hand placement
_pins_now = json.loads((SCRIPT_DIR / "edits" / "pins.json").read_text()) if (SCRIPT_DIR / "edits" / "pins.json").exists() else {}
_stage = defaultdict(list)
for c in records:
    if (seen_meta.get(c, {}).get("times_seen") or c in _pins_now or c in UNPLACED
            or region_of[c] == "outer_isles" or c not in xy):
        continue
    UNPLACED.add(c)
    _stage[region_of[c]].append(c)
for reg_, mem in _stage.items():
    spec_ = REGIONS[reg_]
    sx_, sy_ = clamp_to_land(spec_["anchor"][0] - spec_["rx"] * 0.4,
                             spec_["anchor"][1] + spec_["ry"] * 0.4, spec_["anchor"])
    staging_ring(sorted(mem), sx_, sy_)

# every fast-track artist holds an unvisited town, staged with the arrivals
for c in list(records):
    if "fast_track" in records[c].get("sources", []) and not seen_meta.get(c, {}).get("times_seen"):
        SIZE_OVERRIDE[c] = "town"
        UNPLACED.add(c)
        reg_ = region_of[c]
        spec_ = REGIONS[reg_]
        sx_, sy_ = clamp_to_land(spec_["anchor"][0] + spec_["rx"] * 0.45,
                                 spec_["anchor"][1] - spec_["ry"] * 0.45, spec_["anchor"])
        jr2 = random.Random(f"{RNG_SEED}:ft:{c}")
        xy[c] = (sx_ + (jr2.random() - 0.5) * 26, sy_ + (jr2.random() - 0.5) * 20)

# island decree: applied after pins by explicit instruction (supersedes)
DECREE_MOVES = {
    "Danielle Ponder": ("delta_coast", (190.0, 556.0)),   # joins Nichols on The Lonesome
    "Ziggy Marley": ("river_port", (651.0, 611.0)),       # Reggae Isle (Mavis's old ground)
    "Jah Works": ("river_port", (655.5, 617.5)),
}
DECREE_ASHORE = {}   # Mavis Staples used to be held ashore in Secondline here; she lives on the Delta shore now, by override and pin

# Hand pins are law: name -> [x, y], applied verbatim, never clamped
pins_path = SCRIPT_DIR / "edits" / "pins.json"
if pins_path.exists():
    for nm, p_ in json.loads(pins_path.read_text()).items():
        if nm in xy:
            xy[nm] = (float(p_[0]), float(p_[1]))
            UNPLACED.discard(nm)   # a pinned settlement is a placed settlement

# ---- source references: a short "why on the map" line per non-seen settlement ----
def _read_tsv(p):
    import csv as _csv
    try:
        return list(_csv.DictReader(open(p), delimiter="\t"))
    except FileNotFoundError:
        return []
_ft_why = {r["Artist"]: (r.get("Why Fast Track") or "").strip()
           for r in _read_tsv(ROOT / "data" / "fast_track.tsv")}
# The follow note and the potentials row are read from the tracking files themselves - the
# same files the rest of this script reads from ROOT - not from a local copy. (Two
# SCRIPT_DIR-relative "cache" TSVs were named here originally; neither ever existed, so these
# two lines of provenance were never produced and every follow read as a bare tier.)
_fm_note = {r["Artist"]: (r.get("Notes") or "").strip()
            for r in _read_tsv(ROOT / "tools" / "research" / "follows" / "follows_master.tsv")}
# One potentials row per artist, the first in file order (Buy, Choose, Sell, Pass, dated
# ascending), as "potential: <venue> <date>". The row's Decision is deliberately left out:
# this file is regenerated only when a map input changes, so a decision copied here would
# lag the live potentials file for days - the venue and date are the stable facts.
_pot = {}
for r in _read_tsv(ROOT / "data" / "live_shows_potential.tsv"):
    a_ = r.get("Artist", "").strip()
    if a_ and a_ not in _pot:
        _pot[a_] = f"potential: {r.get('Venue','?')} {(r.get('Date','') or '')[:10]}".strip()

def _trim(t, n=70):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "\u2026"

def _legacy_ref(c):
    l = LEGACY.get(c)
    if not l:
        return ""
    yrs = l["first"][:4] if l["first"][:4] == l["last"][:4] else f"{l['first'][:4]}-{l['last'][:4]}"
    return f"seen {l['n']}\u00d7 before the history begins ({yrs}, setlist.fm)"

def source_ref(c):
    srcs = records[c].get("sources", [])
    if "legacy" in srcs:
        return _legacy_ref(c)
    if seen_meta.get(c, {}).get("via_history"):
        # whose bill: newest first, two shown, the rest counted
        bills = sorted(set(seen_meta[c].get("bills") or []), reverse=True)
        if bills:
            shown = ", ".join(f"{h} ({d})" for d, h in bills[:2])
            more = f" +{len(bills) - 2} more" if len(bills) > 2 else ""
            return _trim(f"seen as support for {shown}{more}", 96)
        # credited from the Artist column only: a headline bill with no artists.tsv row
        return "seen as headliner (history TSVs; no artists.tsv row)"
    if seen_meta.get(c, {}).get("times_seen") and "seen-support" not in srcs:
        return _legacy_ref(c)   # "" unless the legacy ledger is part of why it is seen
    if "seen-support" in srcs or records[c].get("status") == "seen-support":
        return "history pass: seen as support"
    if "fast_track" in srcs:
        why = _ft_why.get(c, "")
        return _trim(("fast track: " + why) if why else "fast track list")
    if "potential" in srcs and c in _pot:
        return _trim(_pot[c])
    if "potential" in srcs:
        return "on the potentials list"
    if "follow" in srcs:
        note = _fm_note.get(c, "")
        tier = records[c].get("tier") or "untier'd"
        return _trim((f"follow ({tier})" + (": " + note if note else "")))
    return ", ".join(srcs)

# ---- curated adjustments: islands sorted, ruins fall, harbormistresses appointed ----
_pins_law = (json.loads((SCRIPT_DIR / "edits" / "pins.json").read_text())
             if (SCRIPT_DIR / "edits" / "pins.json").exists() else {})
MAP_RENAME = {"New York's Finest": "Every Breath You Take"}   # current performing name
# Curated sizes (including the Delta Coast capital swap) used to be a table
# here; they now live in map_overrides.json with a basis and, where it matters,
# a why - one place for size decrees, one audit over all of them.
RUINS = {"Enter the Haggis", "Talia Segal", "Glen Hansard",
         "Grateful Dead", "David Bowie", "Jimmy Buffett"}   # the legacy ledger's acts that no longer exist
HARBORMISTRESSES = {"Ally Venable Band", "Vanessa Collier", "Sue Foley",
                    "Jackie Venson", "Orianthi", "Queen Latifah",
                    # one per remaining mainland region, promoted in place at
                    # their current size and pin: Secondline, the Foothills,
                    # the Delta, the Woods, the Heartland
                    "ZZ Ward", "Samantha Fish", "Southern Avenue", "Allison Russell",
                    "Valerie June"}

def rename_settlement(old, new):
    if old not in records:
        return
    records[new] = {**records.pop(old), "canonical": new}
    for dmap in (seen_meta, SIZE_OVERRIDE, DISPLAY, OWNED):
        if old in dmap: dmap[new] = dmap.pop(old)
    for smap in (region_of, district_of):
        if old in smap: smap[new] = smap.pop(old)
    if old in xy: xy[new] = xy.pop(old)
    if old in UNPLACED: UNPLACED.discard(old); UNPLACED.add(new)
    for dd in districts.values():
        dd["members"] = [new if m == old else m for m in dd["members"]]
        if dd.get("seat") == old: dd["seat"] = new
for _o, _n in MAP_RENAME.items():
    rename_settlement(_o, _n)

def move_to_region(nm, reg_, stage=True):
    if nm not in records: return
    old_d = district_of.get(nm)
    if old_d in districts and nm in districts[old_d]["members"]:
        districts[old_d]["members"].remove(nm)
    region_of[nm] = reg_
    district_of[nm] = f"{reg_}:arrivals"
    if stage and nm not in _pins_law:
        UNPLACED.add(nm)
        spec_ = REGIONS[reg_]
        jr3 = random.Random(f"{RNG_SEED}:cur:{nm}")
        sx_, sy_ = clamp_to_land(spec_["anchor"][0] + spec_["rx"] * 0.45,
                                 spec_["anchor"][1] - spec_["ry"] * 0.45, spec_["anchor"])
        xy[nm] = (sx_ + (jr3.random() - 0.5) * 24, sy_ + (jr3.random() - 0.5) * 18)

move_to_region("George Clinton & Parliament-Funkadelic", "river_port")
move_to_region("DuPont Brass", "river_port")
move_to_region("Queen Latifah", "river_port")
move_to_region("L\u012bve", "amplified_range", stage=False)   # a hand pin already mainlands him
# Brassie and Sadurn join the Outer Isles roster (final placement is by hand pin)
for m in ("Brassie", "Sadurn"):
    if m in records and region_of.get(m) != "outer_isles":
        old_d = district_of.get(m)
        if old_d in districts and m in districts[old_d]["members"]:
            districts[old_d]["members"].remove(m)
        region_of[m] = "outer_isles"
        district_of[m] = "outer_isles:arrivals"
        if m not in _pins_law:
            UNPLACED.add(m)

# region and size overrides, position untouched (exclude was applied at load, above)
OVERRIDE_SIZE = {}
if _OV:
    for nm, ov in _OV.items():
        if nm not in records or not isinstance(ov, dict):
            continue
        if ov.get("region") and ov["region"] in REGIONS and ov["region"] != region_of.get(nm):
            old_d = district_of.get(nm)
            if old_d in districts and nm in districts[old_d]["members"]:
                districts[old_d]["members"].remove(nm)
            region_of[nm] = ov["region"]
            district_of[nm] = f"{ov['region']}:override"
            # A pinned settlement's position is the owner's, not the auto-layout's --
            # restaging it here would silently discard the pin the moment its
            # region changed underneath it (found via 10 Outer Isles/River Port
            # settlements that had a correct pins.json entry but kept showing
            # unplaced with a different xy, because this block restaged them
            # on every run regardless of the pin). Skip the ellipse check and
            # restage entirely when a pin already exists for this name.
            if nm not in _pins_law:
                spec_o = REGIONS[ov["region"]]
                ex_ = (xy[nm][0] - spec_o["anchor"][0]) / spec_o["rx"]
                ey_ = (xy[nm][1] - spec_o["anchor"][1]) / spec_o["ry"]
                if ex_ * ex_ + ey_ * ey_ > 1.1:   # far outside: restage near the new home
                    jr5 = random.Random(f"{RNG_SEED}:ov:{nm}")
                    sx_, sy_ = clamp_to_land(spec_o["anchor"][0] + spec_o["rx"] * 0.45,
                                             spec_o["anchor"][1] - spec_o["ry"] * 0.45, spec_o["anchor"])
                    xy[nm] = (sx_ + (jr5.random() - 0.5) * 24, sy_ + (jr5.random() - 0.5) * 18)
                    UNPLACED.add(nm)
        if ov.get("size"):
            OVERRIDE_SIZE[nm] = ov["size"]
_decree_pins = (set(json.loads((SCRIPT_DIR / "edits" / "pins.json").read_text()))
                if (SCRIPT_DIR / "edits" / "pins.json").exists() else set())
for nm, (reg_, pt_) in DECREE_MOVES.items():
    if nm in records:
        region_of[nm] = reg_
        if nm not in _decree_pins:      # a fresh pin outranks the decree
            xy[nm] = pt_
        UNPLACED.discard(nm)
for nm, reg_ in DECREE_ASHORE.items():
    if nm in records:
        region_of[nm] = reg_
        if nm in _decree_pins:
            continue
        spec_ = REGIONS[reg_]
        jr7 = random.Random(f"{RNG_SEED}:ashore:{nm}")
        sx_, sy_ = clamp_to_land(spec_["anchor"][0] - spec_["rx"] * 0.3,
                                 spec_["anchor"][1] - spec_["ry"] * 0.5, spec_["anchor"])
        xy[nm] = (sx_ + (jr7.random() - 0.5) * 20, sy_ + (jr7.random() - 0.5) * 14)
        UNPLACED.add(nm)

# Region ghost boundaries are hand-built polygons, one per mainland region.
# They began as generated convex hulls clipped against every neighbor's
# bisector, but the member clouds along some boundaries are too intermixed for
# any bisector position to serve both sides, so each was worked out by hand
# against live settlement data. Outer Isles has no polygon by decision: its
# settlements sit on the pegs off the headstock, and the sea around them
# already reads as the boundary; the label alone marks the region.
#
# Neighbors share their borders vertex for vertex, so no land sits between
# two regions and no two regions overlap. Where a region meets the sea
# its edge runs a few units offshore: those runs are the mainland outline
# (build/coast.json) offset 5 units out and simplified at 2.5, so they follow
# the coast without crossing it. Two stretches are unclaimed on purpose -
# the Gospel Desert south of the Judith Hill -> Ruthie Foster -> Danielle Nicole
# road (Delta Coast's south edge dips only far enough to take in that road's
# bend), and the fretboard north of the Amplified Range.
#
# Two rivers are borders, and there the edge follows the river's centerline
# (its painted ribbon in art/map.svg, simplified at 0.75) bend for bend:
#   The Big Muddy, from The Source south: Quiet Woods holds the west bank and
#     Steel Foothills the east, each down to where its straight southern border
#     meets the river; Secondline holds both banks below that.
#   The creek that reaches the west coast at Valerie June's harbor: from
#     Pokey LaFarge to the sea, Quiet Woods holds the north bank and Heartland
#     the south.
# The shared points:
#   [620, 292]        Range / Quiet Woods / Steel Foothills, just east of the
#                     Larkin Poe -> Sue Foley road; the Woods/Foothills border
#                     runs east of that road, passing north of Larkin Poe, then
#                     through The Source to the head of the Big Muddy
#   [713.1, 400]      Range / Steel Foothills, at the coast
#   [609.5, 472.8]    Quiet Woods / Steel Foothills / Secondline, on the Big
#                     Muddy: the Woods' southern line carried east to the river
#   [615.7, 503.6]    Steel Foothills / Secondline, on the Big Muddy: the
#                     Foothills' southeastern line carried west to the river
#   [508, 457.2]      Quiet Woods / Heartland / Secondline
#   [416.3, 397.5]    Quiet Woods / Heartland, where their straight border meets
#                     the creek, by Pokey LaFarge
#   [463.2, 591.1]    Heartland / Secondline at the desert's edge, south of Volume
#   [438.3, 600.4]    Heartland / Delta Coast at the desert's edge; the two share
#                     one straight border from here to the west coast
# Every pinned settlement inside a polygon takes that polygon's region (see the
# pin pass that follows), so a region's coverage is complete by construction;
# only pins outside every polygon keep a region the polygons don't decide.
MANUAL_HULL = {
    "delta_coast": [
        [124.6, 587.1], [157.8, 537.6], [241.5, 422.5], [438.3, 600.4],
        [388.3, 607.3], [363.2, 619.0], [331.9, 621.5], [300.0, 622.5],
        [244.3, 632.1], [161.1, 609.7],
    ],
    "amplified_range": [
        [620.0, 292.0], [603.0, 250.0], [592.3, 206.9], [751.6, 138.6],
        [834.75, 133.6], [941.0, 144.0], [863.6, 254.6], [726.0, 398.0],
        [713.1, 400.0],
    ],
    "slide_foothills": [
        [620.0, 292.0], [713.1, 400.0], [726.0, 398.0], [724.4, 422.0],
        [720.7, 435.4], [728.1, 445.0], [635.9, 493.1], [615.7, 503.6],
        [612.7, 498.5], [607.7, 494.1], [606.1, 489.2], [609.5, 472.8],
        [611.6, 469.4], [611.8, 464.4], [613.6, 461.7], [608.0, 452.3],
        [606.9, 445.1], [604.1, 442.6], [603.4, 437.9], [604.6, 434.3],
        [598.9, 428.7], [602.4, 419.8], [596.7, 415.5], [595.7, 412.4],
        [592.1, 410.3], [592.3, 406.6], [595.7, 402.5], [596.9, 398.7],
        [594.1, 396.5], [589.4, 396.4], [587.1, 394.0], [587.5, 389.7],
        [591.7, 388.1], [592.7, 384.9], [586.2, 378.2], [584.0, 360.0],
        [590.0, 351.0], [601.0, 346.0], [612.0, 318.0],
    ],
    "heartland": [
        [241.5, 422.5], [250.2, 411.6], [250.5, 398.2], [263.5, 390.7],
        [271.3, 379.7], [289.0, 376.7], [295.4, 367.0], [306.7, 367.3],
        [308.3, 353.5], [311.6, 353.3], [316.8, 353.2], [319.3, 348.5],
        [322.6, 353.3], [329.1, 352.1], [339.7, 355.2], [352.5, 362.9],
        [365.6, 360.2], [367.4, 367.0], [371.0, 369.2], [373.5, 375.2],
        [376.4, 376.1], [379.4, 375.5], [381.6, 378.0], [386.7, 379.7],
        [389.1, 385.4], [396.1, 384.9], [398.4, 390.1], [402.3, 390.4],
        [408.8, 394.8], [416.3, 397.5], [508.0, 457.2], [462.2, 544.7],
        [463.2, 591.1], [438.3, 600.4],
    ],
    "river_port": [
        [463.2, 591.1], [462.2, 544.7], [508.0, 457.2], [609.5, 472.8],
        [606.1, 489.2], [607.7, 494.1], [612.7, 498.5], [615.7, 503.6],
        [635.9, 493.1], [728.1, 445.0], [728.4, 462.6], [733.3, 467.7],
        [732.1, 533.3], [728.0, 543.9], [733.9, 553.2], [730.9, 564.8],
        [733.1, 572.0], [723.9, 581.2], [715.4, 583.6], [715.4, 587.7],
        [665.6, 693.5], [647.2, 699.5],
    ],
    "quiet_woods": [
        [308.3, 353.5], [307.7, 342.2], [303.4, 337.6], [305.3, 318.5],
        [321.3, 280.0], [344.7, 258.5], [346.8, 246.8], [382.8, 229.3],
        [400.9, 229.5], [404.5, 217.2], [415.5, 206.8], [426.9, 203.3],
        [435.8, 207.0], [461.7, 203.1], [472.6, 211.1], [484.0, 200.2],
        [490.7, 198.8], [509.6, 203.1], [513.6, 208.2], [533.9, 208.3],
        [537.7, 212.2], [560.5, 208.6], [568.0, 216.3], [592.3, 206.9],
        [603.0, 250.0], [620.0, 292.0], [612.0, 318.0], [601.0, 346.0],
        [590.0, 351.0], [584.0, 360.0], [586.2, 378.2], [592.7, 384.9],
        [591.7, 388.1], [587.5, 389.7], [587.1, 394.0], [589.4, 396.4],
        [594.1, 396.5], [596.9, 398.7], [595.7, 402.5], [592.3, 406.6],
        [592.1, 410.3], [595.7, 412.4], [596.7, 415.5], [602.4, 419.8],
        [598.9, 428.7], [604.6, 434.3], [603.4, 437.9], [604.1, 442.6],
        [606.9, 445.1], [608.0, 452.3], [613.6, 461.7], [611.8, 464.4],
        [611.6, 469.4], [609.5, 472.8], [508.0, 457.2], [416.3, 397.5],
        [408.8, 394.8], [402.3, 390.4], [398.4, 390.1], [396.1, 384.9],
        [389.1, 385.4], [386.7, 379.7], [381.6, 378.0], [379.4, 375.5],
        [376.4, 376.1], [373.5, 375.2], [371.0, 369.2], [367.4, 367.0],
        [365.6, 360.2], [352.5, 362.9], [339.7, 355.2], [329.1, 352.1],
        [322.6, 353.3], [319.3, 348.5], [316.8, 353.2], [311.6, 353.3],
    ],
}

def point_in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside

# ---- a pin inside a region's border decides the region ----
# Without this, region comes from FORCED_REGION, Last.fm tags or neighbor votes,
# and the tags and the graph change under a settlement from one rebuild to the
# next while its pin stays put - a pinned Quiet Woods hamlet would wake up in the
# Outer Isles. Moving a pin across a border is how a settlement is rehomed, so a
# pin inside a polygon beats every other source of region: FORCED_REGION, the
# moves above and map_overrides.json. A pin outside every polygon (an islet, the
# unclaimed desert or fretboard) keeps the region those gave it.
def hull_region(x, y):
    for reg_, poly in MANUAL_HULL.items():
        if point_in_poly(x, y, poly):
            return reg_
    return None

_ov_region = {nm: ov["region"] for nm, ov in _OV.items() if isinstance(ov, dict) and ov.get("region")}
for nm, pt_ in sorted(_pins_law.items()):
    if nm not in records:
        continue
    reg_ = hull_region(*pt_)
    if not reg_ or reg_ == region_of.get(nm):
        continue
    if _ov_region.get(nm) and _ov_region[nm] != reg_:
        print(f"  pin decides region: {nm} is {reg_} (map_overrides.json says {_ov_region[nm]})")
    old_d = district_of.get(nm)
    if old_d in districts and nm in districts[old_d]["members"]:
        districts[old_d]["members"].remove(nm)
    region_of[nm] = reg_
    district_of[nm] = f"{reg_}:pinned"
    UNPLACED.discard(nm)

# decreed capitals, read once every region is final
for nm, sz in OVERRIDE_SIZE.items():
    if sz != "capital":
        continue
    reg_ = region_of[nm]
    if reg_ in DECREED:
        sys.exit(f"map_overrides.json: two decreed capitals in {reg_}: "
                 f"{DECREED[reg_]} and {nm} - the file has to say which")
    DECREED[reg_] = nm

for did in [d_ for d_, dd in districts.items()
            if dd["region"] == "outer_isles" and not dd["members"]]:
    del districts[did]

# On the rise. A settlement seen in RISE_YEAR is one of three things: "founded" (first
# seen that year), "grew" (seen before, and its computed size is a class above what the
# same rules give without that year's shows) or "revisited" (seen again, same class).
# The earlier size holds today's follow tier and purchases fixed, so only shows and VIP
# nights move it. Capital counts as city here, as it does on the cards. A size the
# builder does not compute (SIZE_OVERRIDE: a discovered add, a fast-track town) is never
# reported as grown, and neither is a capital that holds its seat by decree.
RISE_STEP = {"waystation": 0, "hamlet": 1, "village": 2, "town": 3, "city": 4, "capital": 4}
def rise_of(c, auto_size):
    m = seen_meta.get(c, {})
    ts = m.get("times_seen", 0)
    if not RISE_YEAR or not ts:
        return None
    if not (YEAR_SEEN.get(c, 0) or (m.get("most_recent") or "")[:4] == RISE_YEAR):
        return None
    shows = max(min(YEAR_SEEN.get(c, 0), ts), 1)
    first = (m.get("first") or "")[:4]
    pre = ts - shows
    if c in LEGACY or (first and first < RISE_YEAR):
        pre = max(pre, 1)
    elif first == RISE_YEAR:
        pre = 0
    if pre <= 0:
        return {"kind": "founded", "shows": shows}
    if c in SIZE_OVERRIDE or c in DECREED.values():   # a decreed seat is held, not earned
        return {"kind": "revisited", "shows": shows}
    earned = (3 * min(pre, 8) + 2 * max(m.get("vip", 0) - YEAR_VIP.get(c, 0), 0)
              + TIER_SCORE.get(records[c].get("tier"), 0))
    if earned >= 12:
        prev = "city"
    else:
        s_prev = earned + (score(c) - shows_score(c))
        prev = "town" if s_prev >= 6 else "village" if s_prev >= 3.5 else "hamlet"
    if RISE_STEP[auto_size] > RISE_STEP[prev]:
        return {"kind": "grew", "from": prev, "shows": shows}
    return {"kind": "revisited", "shows": shows}

settlements = []
reg_max = {reg: max((shows_score(c) for c in records if region_of[c] == reg), default=0)
           for reg in REGIONS}
for c in sorted(records):
    s = score(c)
    reg = region_of[c]
    spec = REGIONS[reg]
    x, y = xy[c]
    m = seen_meta.get(c, {})
    auto_size = SIZE_OVERRIDE.get(c) or size_tier(c, s, reg_max[reg])
    settlements.append({
        "id": records[c]["id"], "name": c,
        **({"label": DISPLAY[c]} if c in DISPLAY else {}),
        "region": reg, "district": district_of.get(c),
        "size": OVERRIDE_SIZE.get(c) or auto_size,
        "auto_size": auto_size,   # what the builder would say with no override
        "score": round(s, 1),
        "xy": [round(x, 1), round(y, 1)],
        "region_uv": [round((x - (spec["anchor"][0]-spec["rx"])) / (2*spec["rx"]), 4),
                      round((y - (spec["anchor"][1]-spec["ry"])) / (2*spec["ry"]), 4)],
        "flags": {k: v for k, v in {
            "faded": faded(c),
            "legacy": records[c].get("tier") == "Legacy" or c in LEGENDS,
            "unvisited": not m.get("times_seen"),
            "unplaced": c in UNPLACED,
            "ruin": c in RUINS,
            "harbormistress": c in HARBORMISTRESSES,
        }.items() if v},
        "src": source_ref(c),
        "times_seen": m.get("times_seen", 0), "vip": m.get("vip", 0),
        "tier": records[c].get("tier"),
        **({"legacy_shows": LEGACY[c]["n"]} if c in LEGACY else {}),
        **({"rise": _rise} if (_rise := rise_of(c, auto_size)) else {}),
    })

# ---- override audit: is each size override still doing what it was saved to do? ----
# An override records a target; its basis records what the builder said at the
# time (auto_size, score, date - stamped by the editor). Comparing today's
# auto_size to both answers the question a bare target cannot: a promotion whose
# artist has since been seen enough to earn the size on their own is redundant;
# one whose artist has grown past it has flipped into a cap; a demotion whose
# artist has slipped below it has flipped into a lift. Decrees are exempt - a
# capital override IS the decree, and the region cap is derived from it.
SIZE_RANK = {"waystation": 0, "hamlet": 1, "village": 2, "town": 3, "city": 4, "capital": 5}
_auto_of = {st["name"]: st["auto_size"] for st in settlements}
_score_of = {st["name"]: st["score"] for st in settlements}
override_audit = []
for nm, ov in sorted(_OV.items()):
    if not isinstance(ov, dict) or ov.get("exclude"):
        continue
    if nm not in records:
        override_audit.append({"name": nm, "class": "orphan",
                               "override": ov.get("size"), "region": ov.get("region")})
        continue
    if not ov.get("size"):
        continue
    want, auto = ov["size"], _auto_of[nm]
    basis = ov.get("basis") if isinstance(ov.get("basis"), dict) else None
    row = {"name": nm, "override": want, "auto": auto, "score": _score_of[nm]}
    if basis:
        row["basis"] = basis
    if want == "capital":
        cls = "decree"
    elif want == auto:
        cls = "redundant"
    elif basis and basis.get("size") in SIZE_RANK:
        then = (SIZE_RANK[want] > SIZE_RANK[basis["size"]]) - (SIZE_RANK[want] < SIZE_RANK[basis["size"]])
        now = (SIZE_RANK[want] > SIZE_RANK[auto]) - (SIZE_RANK[want] < SIZE_RANK[auto])
        if auto == basis["size"]:
            cls = "unchanged"
        elif now == then:
            cls = "still-promotion" if now > 0 else "still-demotion"
        else:
            cls = "flipped"
    else:
        cls = ("promotion" if SIZE_RANK[want] > SIZE_RANK[auto] else "demotion") + " (no basis)"
    row["class"] = cls
    override_audit.append(row)
_audit_counts = Counter(r["class"] for r in override_audit)
for cls_ in ("flipped", "redundant", "orphan"):
    for r in override_audit:
        if r["class"] == cls_:
            print(f"  override {cls_:9s} {r['name']}: override={r['override']} auto={r.get('auto')}"
                  + (f" basis={r['basis'].get('size')}" if r.get("basis") else ""))

if args.prune_overrides and _OV:
    _today = __import__("datetime").date.today().isoformat()
    changed = []
    for r in override_audit:
        ov = _OV[r["name"]]
        if r["class"] == "orphan":
            # An orphan that carries a region is kept: the act is only off the
            # roster for now (a pruned potentials row, a lapsed follow), and its
            # home should not snap back to an automatic one when it returns.
            # An act left off for a passed show is the exception: its override
            # goes, region and all.
            if ov.get("region") and r["name"] not in PASSED:
                continue
            del _OV[r["name"]]
            changed.append(f"dropped {r['name']} ({'passed show' if r['name'] in PASSED else 'orphan'})")
        elif r["class"] == "redundant":
            for k in ("size", "basis", "why"):
                ov.pop(k, None)
            changed.append(f"dropped size on {r['name']} (redundant: {r['auto']})")
            if not ov:
                del _OV[r["name"]]
        elif r["class"] != "decree" and not r.get("basis"):
            ov["basis"] = {"size": r["auto"], "score": r["score"], "at": _today}
            changed.append(f"backfilled basis on {r['name']} ({r['auto']}, {r['score']})")
    if changed:
        # same shape the in-page editor writes: JSON.stringify(x, null, 1) + newline
        _OV_PATH.write_text(json.dumps(_OV, indent=1, ensure_ascii=False) + "\n")
        print(f"pruned map_overrides.json ({len(changed)} changes):")
        for ch in changed:
            print("  " + ch)

# Pins for acts left off by a passed show go the same way, under the same flag.
_PINS_PATH = SCRIPT_DIR / "edits" / "pins.json"
if args.prune_overrides and PASSED and _PINS_PATH.exists():
    _pins_all = json.loads(_PINS_PATH.read_text())
    _dead = sorted(nm for nm in _pins_all if nm in PASSED)
    if _dead:
        for nm in _dead:
            del _pins_all[nm]
        _PINS_PATH.write_text(json.dumps(_pins_all, indent=1, ensure_ascii=False) + "\n")
        print(f"pruned pins.json ({len(_dead)} passed-show pins): " + ", ".join(_dead))

# A capital stranded in an outskirts district renames it as its own seat.
cap_by_reg = {st["region"]: st["name"] for st in settlements if st["size"] == "capital"}
for did, d in districts.items():
    if did.endswith(":outskirts") and cap_by_reg.get(d["region"]) in d["members"]:
        cap = cap_by_reg[d["region"]]
        word = re.sub(r"[^A-Za-z]", "", cap.split()[-1]) or "Capital"
        sfx = REGIONS[d["region"]]["toponym_suffixes"][0]
        d["seat"] = cap
        d["suggested_name"] = f"{word} {sfx}"

# A region absent from MANUAL_HULL (Outer Isles) gets hull=null and map.html
# draws no boundary for it - the label still renders from labels.json.
region_hulls = dict(MANUAL_HULL)

# ---- placement flags: the editor's worklist, three kinds of "needs a hand" ----
# unplaced  the builder staged it in a ring; the position means nothing (set above)
# unpinned  builder-positioned, no pins.json entry: the only marks that can move
#           on a rebuild, since everything else is pinned - a look, not always a drag
# stray     pinned, but the pin lies outside its region's polygon. A pin inside any
#           polygon takes that polygon's region, so this only catches a pin outside
#           every polygon whose region is a mainland one - a known outlier or a
#           settlement that has drifted off the land. Advisory.
# All three are mainland-only: Outer Isles sits on fixed pegs with no polygon.
# map.html re-derives unpinned and stray against the live pins.json before it
# draws, the same way it applies live pin positions, so a pin saved after the
# last rebuild is honoured immediately.
# Pinned outside their region's polygon on purpose. Taj Farrant holds Farrant
# Rock, his own islet at the top of the headstock (a labels.json island, not a
# tuning-peg isle), while remaining a Range citizen - the polygon is not meant
# to reach him, and he is not a placement to fix.
STRAY_EXEMPT = {"Taj Farrant"}

for st in settlements:
    if st["region"] == "outer_isles" or st["flags"].get("unplaced") or st["name"] in STRAY_EXEMPT:
        continue
    if st["name"] not in _pins_law:
        st["flags"]["unpinned"] = True
    elif region_hulls.get(st["region"]) and not point_in_poly(*st["xy"], region_hulls[st["region"]]):
        st["flags"]["stray"] = True

# Graph edges, as data. These used to be emitted as "routes" with a render class
# (ferry / pass / highway, plus gateway corridor points) for an overlay to draw;
# that vocabulary now belongs to the hand-owned thoroughfares, and the painted map
# draws those instead. The edges stay in the file as graph_edges so the corridor
# analysis and anything else that asks "who is connected to whom, and how" keeps
# its source - provenance only, nothing about how to draw a line.
graph_edges = []
for key, cls in sorted(edges.items(), key=lambda kv: sorted(kv[0])):
    a, b = sorted(key)
    if a not in region_of or b not in region_of:
        continue
    graph_edges.append({"a": a, "b": b, "cls": cls, "crossRegion": region_of[a] != region_of[b]})

# ---- labels.json is the single authority for every label placement ----
# {"regions": {id: {xy, size, lines?}}, "islands": {name: xy}, "waters": {name: xy}}
# Edit by hand, or drag labels in map.html edit mode and export the file.
# Regions fall back to spec/anchor; islands and waters not in the file are not drawn.
_labels_path = SCRIPT_DIR / "edits" / "labels.json"
LABELS = (json.loads(_labels_path.read_text())
          if _labels_path.exists() else {"regions": {}, "islands": {}, "waters": {}})

out = {
    "water_labels": [{"name": nm_, "xy": xy_} for nm_, xy_ in LABELS["waters"].items()],
    "canonical_islets": [
        {"xy": [185, 617], "r": [10, 7]},    # Foremothers
        {"xy": [216, 641], "r": [11, 7]},    # Kings' Rest
        {"xy": [658, 636], "r": [11, 8]},    # Funk Atoll landing
    ],
    "island_labels": [{"name": nm_, "xy": xy_} for nm_, xy_ in LABELS["islands"].items()],
    "meta": {"generated_from": idx.get("generated"), "seed": RNG_SEED,
             "rise_year": RISE_YEAR,   # the year the cards' "on the rise" counts cover
             # roster names that are NOT settlements on purpose: the map page's
             # staleness banner subtracts these before calling the map "behind"
             # passed-show acts are listed with the exclusions for that banner,
             # and on their own under "passed" so the two can be told apart
             "excluded": sorted(OFF_MAP),
             "passed": sorted(PASSED),
             "merged": dict(sorted(MERGES.items())),
             "suppressed": sorted(SUPPRESSED_CREDIT),
             # pinned outside their polygon on purpose; map.html re-derives stray
             # from the live pins and must skip these the way the builder does
             "stray_exempt": sorted(STRAY_EXEMPT),
             "pins_hash": hashlib.md5((SCRIPT_DIR / "edits" / "pins.json").read_bytes()).hexdigest()[:10]
                          if (SCRIPT_DIR / "edits" / "pins.json").exists() else None,
             "overrides_hash": hashlib.md5((SCRIPT_DIR / "edits" / "map_overrides.json").read_bytes()).hexdigest()[:10]
                          if (SCRIPT_DIR / "edits" / "map_overrides.json").exists() else None,
             "decreed_capitals": dict(sorted(DECREED.items())),
             "override_audit": override_audit,
             "override_audit_counts": dict(sorted(_audit_counts.items())),
             "counts": {"settlements": len(settlements), "graph_edges": len(graph_edges),
                        "districts": len(districts)}},
    "canvas": CANVAS,
    "regions": [{"id": rid, **{k: v for k, v in spec.items()
                               if k not in ("toponym_suffixes", "toponym_prefixes")},
                 "anchor": list(spec["anchor"]),
                 "label_xy": LABELS["regions"].get(rid, {}).get("xy",
                              list(spec.get("label_xy", spec["anchor"]))),
                 "label_lines": LABELS["regions"].get(rid, {}).get("lines",
                              spec.get("label_lines")),
                 "label_size": LABELS["regions"].get(rid, {}).get("size",
                              spec.get("label_size")),
                 "hull": region_hulls.get(rid)} for rid, spec in REGIONS.items()],
    "waterways": [{**w, "points": [list(p) for p in w["points"]]} for w in WATERWAYS],
    # the lakes as circles, so the page's label placement can treat water as an obstacle
    "lakes": [{"name": n_, "xy": list(p_), "r": LAKE_R[w["id"]]}
              for w in WATERWAYS if w["id"] in LAKE_R for n_, p_ in zip(w["names"], w["points"])],
    "districts": [{"id": did, **d} for did, d in sorted(districts.items())],
    "settlements": settlements,
    "graph_edges": graph_edges,
}
OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(f"wrote {OUT}: {len(settlements)} settlements, {len(graph_edges)} graph edges, "
      f"{len(districts)} districts")
for reg in REGIONS:
    n = sum(1 for s in settlements if s["region"] == reg)
    cap = next((s["name"] for s in settlements if s["region"] == reg and s["size"] == "capital"), "-")
    print(f"  {reg:16s} {n:3d} settlements, capital: {cap}")
