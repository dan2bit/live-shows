#!/usr/bin/env python3
"""The items ledger: everything owned from artists, and who signed it.

Two hand-kept files, both plain tab-joined TSV with `-` for an empty cell:

    data/items.tsv                         one row per thing owned
    data/show_goals/item_signatures.tsv    one row per signature on an item

An item's number (item_id) is permanent. New items are appended with the next
number; a row is never renumbered or reused, because photo links, issue
comments (`item=73`) and the photo crosswalk all name items by number.

items.tsv columns
    item_id        permanent number
    artist         the act the item belongs to (the band, for a member's item)
    title          release or item name; `-` for a bare pick or setlist
    kind           cd, vinyl, digital-album, digital-track, poster, shirt,
                   setlist, pick, print, other
    acquired       show, vip, mail, crowdfund, bandcamp, download, raffle,
                   gift, own (the owner's own photo, printed), or `-` if unknown
    paid           Y, N or ? - whether it was paid for (a VIP bundle item is Y)
    acquired_date  YYYY, YYYY-MM or YYYY-MM-DD, as precisely as is known
    venue          where it was acquired, when that was a show
    status         received, pending for an order not yet arrived, or given-away
                   for an item bought and given to someone else. A given-away
                   row stays in the ledger (deleting a Bandcamp row would let
                   the next import add it back) but is not owned: it is left
                   out of needs-photo, bring, owned and the purchase signal
    photo_ref      share link to the item's photo
    source_key     `bandcamp:<type>:<id>` for a Bandcamp purchase, else `-`
    notes          provenance and context; names only, never prices or orders

item_signatures.tsv columns
    item_id, signer, attribution (`of <band>` for a member, else `-`),
    show_date, venue, photo_ref (a close-up of the signature, optional),
    legible, confidence (high, medium, low), notes

    python3 tools/items/ledger.py check
    python3 tools/items/ledger.py needs-photo [--signed] [--since DATE] [--kind K] [--markdown]
    python3 tools/items/ledger.py bring [--show DATE | --artist NAME ...]
    python3 tools/items/ledger.py bring --show DATE --approve 245 [--approve 238]
    python3 tools/items/ledger.py owned [--show DATE | --artist NAME ...]
    python3 tools/items/ledger.py show 73
    python3 tools/items/ledger.py set-photo 73 https://photos.../share/KEY
    python3 tools/items/ledger.py add --artist "Eric Johanson" --kind cd --title "Open Bayou" \\
        --acquired show --paid Y --date 2026-10-20 --venue "Hamilton Live"
    python3 tools/items/ledger.py sign 80 --signer "Eric Johanson" --date 2026-10-20 \\
        --venue "Hamilton Live" --confidence high
    python3 tools/items/ledger.py import-bandcamp

needs-photo lists physical items only: a download has nothing to photograph.
An unsigned CD or LP is left out too (--with-unsigned-releases adds them back):
a release looks like every other copy until someone signs it, so its photo is
taken once it is signed. Unsigned picks, setlists and posters are one of a
kind and are still listed.

bring answers "what could go to this show to be signed?". It lists every
received, unsigned physical item whose artist is on an upcoming bill, as
headliner or support, or is tied to an act on it by an `of <band>` attribution
in the item, hat or book signature logs (a member's solo CD for the band's
show, and the other way round). It also lists a signed item of a joint
billing that one of the billing's principals has not signed yet, for that
principal's own show or the billing's: the `joint-set` principal rows of
data/bill_annotations.tsv name them, and the line says whose signature the
item still lacks. No other signed item is listed. With no
argument it covers every upcoming show
in data/live_shows_current.tsv; --show narrows it to one night and --artist
asks about named acts instead. It only lists. Nothing is marked as wanted or
brought in the ledger itself: the choice is made by hand each time and written
on that show's calendar event as a `Bring:` line, and an item that comes back
signed gets a signature row like any other.

--approve records that choice where the site can read it. Each approved item
becomes a row of data/show_goals/bring.tsv (show_date, artist, item_id, notes),
with `artist` the act on the bill the item was matched through. The site shows
a planned badge on that show for that act, and a completed one once the same
item has a signature dated that night. Only an item `bring --show` lists for
the night can be approved. Rows are kept after the show; `check` validates
them.

owned answers "what do I already have from the acts on this bill?". It lists
every CD and LP in the ledger by an act on an upcoming bill, signed or not,
received or still on order, one line per title, and prints the line that goes
on the show's calendar event: `DO NOT BUY AGAIN: <title>; <title> (signed)`.
Acts are matched the way bring matches them: headliner and support, members
and their bands, and the principals of a joint billing. Downloads and
everything that is not a CD or LP are left out. It only reads; nothing is
approved or recorded.

import-bandcamp appends every owned row of the Bandcamp export that the ledger
does not hold yet, matched on Bandcamp's own catalogue id, and never removes
or renumbers anything.

Every write command validates the result before saving, so a file that would
fail `check` is never written. Editing the two files by hand is also fine;
run `check` afterwards.
"""
import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ITEMS = REPO_ROOT / "data" / "items.tsv"
SIGNATURES = REPO_ROOT / "data" / "show_goals" / "item_signatures.tsv"
BANDCAMP = REPO_ROOT / "tools" / "research" / "follows" / "dan2bit-bandcamp-collection.tsv"
CURRENT = REPO_ROOT / "data" / "live_shows_current.tsv"
PLANS = REPO_ROOT / "data" / "show_goals" / "bring.tsv"
# Signature logs whose `of <band>` attributions say who belongs to which act.
MEMBER_LOGS = (SIGNATURES,
               REPO_ROOT / "data" / "show_goals" / "hat_signatures.tsv",
               REPO_ROOT / "data" / "show_goals" / "book_signatures.tsv")
# Joint billings: a `principal` row with shape `joint-set` names an act that
# performs under the billing's name.
BILLINGS = REPO_ROOT / "data" / "bill_annotations.tsv"

ITEM_COLS = ["item_id", "artist", "title", "kind", "acquired", "paid", "acquired_date",
             "venue", "status", "photo_ref", "source_key", "notes"]
SIG_COLS = ["item_id", "signer", "attribution", "show_date", "venue",
            "photo_ref", "legible", "confidence", "notes"]
PLAN_COLS = ["show_date", "artist", "item_id", "notes"]

KINDS = ("cd", "vinyl", "digital-album", "digital-track", "poster", "shirt",
         "setlist", "pick", "print", "other")
DIGITAL_KINDS = ("digital-album", "digital-track")
# Releases: photographed once signed, not before (see needs-photo above).
PHOTO_ONCE_SIGNED = ("cd", "vinyl")
ACQUIRED = ("show", "vip", "mail", "crowdfund", "bandcamp", "download", "raffle", "gift", "own", "")
PAID = ("Y", "N", "?")
STATUS = ("received", "pending", "given-away")
GIVEN_AWAY = "given-away"
CONFIDENCE = ("high", "medium", "low", "")
# Ledger kind -> the memorabilia/ leaf the photo library tags it with.
SUBTYPE_OF = {"cd": "cd", "vinyl": "vinyl", "poster": "poster", "setlist": "setlist",
              "pick": "pick", "print": "photo-print"}
DATE = re.compile(r"^(?:\d{4}(?:-\d{2}(?:-\d{2})?)?)?$")
ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Typographic punctuation that must be typed as its ASCII form in data files.
FANCY = re.compile("[‘’“”–—… ]")


# ── reading and writing ────────────────────────────────────────────────────

def _read(path, cols, problems=None):
    """Rows as dicts with `-` read as "". Shape problems are appended to
    `problems` when given, else they stop the run."""
    name = str(path.relative_to(REPO_ROOT))
    found = []
    text = path.read_text(encoding="utf-8")
    if "\r" in text:
        found.append("%s: has CR line endings; LF only" % name)
    if not text.endswith("\n") or text.endswith("\n\n"):
        found.append("%s: must end with exactly one newline" % name)
    lines = text.rstrip("\n").split("\n")
    if lines[0].split("\t") != cols:
        found.append("%s: header must be %s" % (name, " | ".join(cols)))
    rows = []
    for n, line in enumerate(lines[1:], start=2):
        cells = line.split("\t")
        if len(cells) != len(cols):
            found.append("%s line %d: %d cells, expected %d" % (name, n, len(cells), len(cols)))
            continue
        if any(c == "" or c != c.strip() for c in cells):
            found.append("%s line %d: an empty cell is `-`, and no cell has edge spaces" % (name, n))
        if FANCY.search(line):
            found.append("%s line %d: typographic quote or dash; use ASCII punctuation" % (name, n))
        row = {c: ("" if v.strip() == "-" else v.strip()) for c, v in zip(cols, cells)}
        row["_line"] = n
        rows.append(row)
    if problems is None:
        if found:
            sys.exit("\n".join(found))
    else:
        problems.extend(found)
    return rows


def _render(rows, cols):
    lines = ["\t".join(cols)]
    for r in rows:
        lines.append("\t".join((r.get(c) or "-").replace("\t", " ").strip() or "-" for c in cols))
    return "\n".join(lines) + "\n"


def load_items():
    return _read(ITEMS, ITEM_COLS)


def load_signatures():
    """{item_id: [signature rows]} in file order."""
    by_item = {}
    for r in _read(SIGNATURES, SIG_COLS):
        by_item.setdefault(r["item_id"], []).append(r)
    return by_item


def get_item(item_id):
    item_id = str(item_id).strip()
    for it in load_items():
        if it["item_id"] == item_id:
            return it
    sys.exit("no item %s in %s" % (item_id, ITEMS.relative_to(REPO_ROOT)))


def validate(items=None, sigs=None):
    """Every problem with the two files (or with the rows given), as text."""
    problems = []
    if items is None:
        items = _read(ITEMS, ITEM_COLS, problems)
    if sigs is None:
        sigs = _read(SIGNATURES, SIG_COLS, problems)
    seen, last, keys = set(), 0, {}
    for it in items:
        where = "items.tsv item %s" % (it["item_id"] or "?")
        if not it["item_id"].isdigit() or int(it["item_id"]) < 1:
            problems.append("%s: item_id must be a positive whole number" % where)
            continue
        num = int(it["item_id"])
        if it["item_id"] in seen:
            problems.append("%s: number used twice" % where)
        if num <= last:
            problems.append("%s: rows must stay in ascending number order" % where)
        seen.add(it["item_id"])
        last = max(last, num)
        if not it["artist"]:
            problems.append("%s: artist is required" % where)
        if it["kind"] not in KINDS:
            problems.append("%s: kind must be one of %s" % (where, ", ".join(KINDS)))
        if it["acquired"] not in ACQUIRED:
            problems.append("%s: acquired must be one of %s" % (where, ", ".join(a for a in ACQUIRED if a)))
        if it["paid"] not in PAID:
            problems.append("%s: paid must be Y, N or ?" % where)
        if not DATE.match(it["acquired_date"]):
            problems.append("%s: acquired_date is YYYY, YYYY-MM or YYYY-MM-DD" % where)
        if it["status"] not in STATUS:
            problems.append("%s: status must be received, pending or given-away" % where)
        if it["photo_ref"] and not it["photo_ref"].startswith("https://"):
            problems.append("%s: photo_ref must be an https link" % where)
        if it["source_key"]:
            if it["source_key"] in keys:
                problems.append("%s: source_key already on item %s" % (where, keys[it["source_key"]]))
            keys[it["source_key"]] = it["item_id"]
    for sg in sigs:
        where = "item_signatures.tsv, item %s signer %s" % (sg["item_id"] or "?", sg["signer"] or "?")
        if sg["item_id"] not in seen:
            problems.append("%s: no such item" % where)
        if not sg["signer"]:
            problems.append("%s: signer is required" % where)
        if sg["attribution"] and not sg["attribution"].startswith("of "):
            problems.append("%s: attribution is `of <band>` or blank" % where)
        if not DATE.match(sg["show_date"]):
            problems.append("%s: show_date is YYYY, YYYY-MM or YYYY-MM-DD" % where)
        if sg["confidence"] not in CONFIDENCE:
            problems.append("%s: confidence must be high, medium or low" % where)
        if sg["photo_ref"] and not sg["photo_ref"].startswith("https://"):
            problems.append("%s: photo_ref must be an https link" % where)
    physical = set(it["item_id"] for it in items if it["kind"] not in DIGITAL_KINDS)
    planned = set()
    for pl in (_read(PLANS, PLAN_COLS, problems) if PLANS.exists() else []):
        where = "bring.tsv, %s item %s" % (pl["show_date"] or "?", pl["item_id"] or "?")
        if not ISO_DAY.match(pl["show_date"]):
            problems.append("%s: show_date is YYYY-MM-DD" % where)
        if not pl["artist"]:
            problems.append("%s: artist is required" % where)
        if pl["item_id"] not in physical:
            problems.append("%s: not a physical item in items.tsv" % where)
        if (pl["show_date"], pl["item_id"]) in planned:
            problems.append("%s: listed twice for this show" % where)
        planned.add((pl["show_date"], pl["item_id"]))
    return problems


def _save(items, sigs):
    """Write both files, refusing a result that would fail `check`."""
    problems = validate(items, sigs)
    if problems:
        sys.exit("not saved:\n" + "\n".join(problems))
    for path, text in ((ITEMS, _render(items, ITEM_COLS)),
                       (SIGNATURES, _render(sigs, SIG_COLS))):
        # open() rather than Path.write_text(): its newline argument needs
        # Python 3.10, and a local checkout may run an older interpreter
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)


def _all():
    return _read(ITEMS, ITEM_COLS), _read(SIGNATURES, SIG_COLS)


# ── questions other tools ask ──────────────────────────────────────────────

def photo_plan(item_id):
    """What the photo library needs to know to file a picture of this item:
    {"show", "artist", "subtype", "signed", "signers"}. `show` is the night the
    item belongs to - where it was last signed, else the show it was acquired
    at - or "" for something that never passed through a show (a mail order)."""
    it = get_item(item_id)
    sigs = load_signatures().get(it["item_id"], [])
    signed_days = sorted(s["show_date"] for s in sigs if ISO_DAY.match(s["show_date"]))
    show = signed_days[-1] if signed_days else ""
    if not show and it["venue"] and ISO_DAY.match(it["acquired_date"]):
        show = it["acquired_date"]
    return {"show": show, "artist": it["artist"], "signed": bool(sigs),
            "signers": [s["signer"] for s in sigs],
            "subtype": SUBTYPE_OF.get(it["kind"], "other")}


def needs_photo(since=None, kinds=None, signed_only=False, with_unsigned_releases=False):
    """Received physical items with no photo link, newest night first. An
    unsigned CD or LP is owed no photo until it is signed, so it is left out
    unless `with_unsigned_releases` is set."""
    sigs = load_signatures()
    out = []
    for it in load_items():
        if it["photo_ref"] or it["kind"] in DIGITAL_KINDS or it["status"] != "received":
            continue
        if kinds and it["kind"] not in kinds:
            continue
        mine = sigs.get(it["item_id"], [])
        if signed_only and not mine:
            continue
        if not mine and it["kind"] in PHOTO_ONCE_SIGNED and not with_unsigned_releases:
            continue
        days = sorted(s["show_date"] for s in mine if ISO_DAY.match(s["show_date"]))
        when = days[-1] if days else it["acquired_date"]
        if since and (when or "") < since:
            continue
        out.append(dict(it, when=when, signers=[s["signer"] for s in mine]))
    out.sort(key=lambda r: (r["when"] or "", int(r["item_id"])), reverse=True)
    return out


def unsigned_items():
    """Received physical items nobody has signed, in item order."""
    sigs = load_signatures()
    return [it for it in load_items()
            if it["status"] == "received" and it["kind"] not in DIGITAL_KINDS
            and it["item_id"] not in sigs]


def _name_forms():
    """scripts/name_forms.py, imported only when a bill has to be matched so
    the rest of the ledger keeps working without it."""
    scripts = str(REPO_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import name_forms
    return name_forms


def _rows(path):
    """A TSV's rows as dicts keyed by its header; a missing file has none."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    header = lines[0].split("\t")
    return [dict(zip(header, ln.split("\t"))) for ln in lines[1:] if ln.strip()]


def _keys(nf, name):
    """Every normalized spelling of a name, and of the acts named inside it."""
    keys = set(nf.identity_keys(name))
    for part in nf.bill_components(name):
        keys |= set(nf.identity_keys(part))
    return keys


def _memberships(nf):
    """[(member keys, band keys)] from each `of <band>` attribution."""
    pairs = []
    for path in MEMBER_LOGS:
        for r in _rows(path):
            signer = (r.get("signer") or "").strip()
            attribution = (r.get("attribution") or "").strip()
            if signer and attribution.startswith("of "):
                pairs.append((_keys(nf, signer), _keys(nf, attribution[3:].strip())))
    return pairs


def _principals(nf):
    """[(act, act keys, billing keys)] for each principal of a joint-set
    billing: acts that perform as one, so a release under the billing's name
    is theirs together. Co-bills with separate or alternating sets are left
    out. A billing is keyed by its own name, not by the acts named inside it."""
    out, seen = [], set()
    for r in _rows(BILLINGS):
        act = (r.get("Act") or "").strip()
        billing = (r.get("Billing") or "").strip()
        if not (act and billing) or (act, billing) in seen:
            continue
        if ((r.get("Role") or "").strip() == "principal"
                and (r.get("Shape") or "").strip() == "joint-set"):
            seen.add((act, billing))
            out.append((act, set(nf.identity_keys(act)), set(nf.identity_keys(billing))))
    return out


def _matcher():
    """A function (acts) -> [(item, via, act, lacks)]: the items those acts
    could sign, in item order. `act` is the act on the bill the item matched;
    `via` repeats it when the link is a membership and not the item's own
    artist; `lacks` is empty for an unsigned item and, for a signed one, names
    the principal who has not signed it."""
    nf = _name_forms()
    pairs = _memberships(nf)
    principals = _principals(nf)
    pool = [(it, _keys(nf, it["artist"])) for it in unsigned_items()]
    sigs = load_signatures()
    signed = [(it, _keys(nf, it["artist"]),
               [set(nf.identity_keys(g["signer"])) for g in sigs[it["item_id"]]])
              for it in load_items()
              if it["status"] == "received" and it["kind"] not in DIGITAL_KINDS
              and it["item_id"] in sigs]

    def match(acts):
        found = {}
        for act in acts:
            own = _keys(nf, act)
            related = set()
            for member, band in pairs:
                if own & band:
                    related |= member
                if own & member:
                    related |= band
            for it, keys in pool:
                if keys & own:
                    found[it["item_id"]] = (it, "", act, "")
                elif keys & related and it["item_id"] not in found:
                    found[it["item_id"]] = (it, act, act, "")
            # A signed item of a joint billing still lacks one of its
            # principals: listed for that principal, billed alone or named
            # inside the billing, and for the billing itself.
            for party in [act] + [c for c in nf.bill_components(act) if c != act]:
                mine = set(nf.identity_keys(party.strip(" ()")))
                for name, who, billing in principals:
                    if not (mine & who or mine & billing):
                        continue
                    for it, keys, signers in signed:
                        if it["item_id"] in found or not keys & billing:
                            continue
                        if any(g & who for g in signers):
                            continue
                        found[it["item_id"]] = (it, "" if mine & billing else act, act, name)
        return [found[k] for k in sorted(found, key=int)]

    return match, nf


RELEASES = ("cd", "vinyl")


def _owned_matcher():
    """A function (acts) -> [(item, signed)]: every CD and LP by those acts,
    their bands, their members and their joint billings, in item order."""
    nf = _name_forms()
    pairs = _memberships(nf)
    principals = _principals(nf)
    sigs = load_signatures()
    pool = [(it, _keys(nf, it["artist"])) for it in load_items()
            if it["kind"] in RELEASES and it["status"] != GIVEN_AWAY]

    def match(acts):
        found = {}
        for act in acts:
            mine = _keys(nf, act)
            for member, band in pairs:
                if mine & band:
                    mine = mine | member
                if mine & member:
                    mine = mine | band
            for party in [act] + [c for c in nf.bill_components(act) if c != act]:
                who = set(nf.identity_keys(party.strip(" ()")))
                for _name, principal, billing in principals:
                    if who & principal:
                        mine = mine | billing
                    if who & billing:
                        mine = mine | principal
            for it, keys in pool:
                if keys & mine:
                    found[it["item_id"]] = (it, it["item_id"] in sigs)
        return [found[k] for k in sorted(found, key=int)]
    return match, nf


def owned_line(items, headliner=""):
    """The calendar line for [(item, signed)]: one entry per title, the act
    named when it is not the headliner, `(signed)` when any copy is signed,
    `(LP)` for vinyl and `(on order)` for one not yet received."""
    seen, order = {}, []
    for it, is_signed in items:
        key = (it["artist"].lower(), (it["title"] or "").lower(), it["kind"])
        if key not in seen:
            seen[key] = {"it": it, "signed": False, "pending": True}
            order.append(key)
        seen[key]["signed"] |= is_signed
        seen[key]["pending"] &= it["status"] == "pending"
    parts = []
    for key in order:
        e, it = seen[key], seen[key]["it"]
        text = it["title"] or it["kind"]
        if it["artist"].lower() != (headliner or "").lower():
            text = "%s - %s" % (it["artist"], text)
        tags = [t for t, on in (("LP", it["kind"] == "vinyl"), ("signed", e["signed"]),
                                ("on order", e["pending"])) if on]
        parts.append(text + (" (%s)" % ", ".join(tags) if tags else ""))
    return "DO NOT BUY AGAIN: " + "; ".join(parts) if parts else ""


def owned(show=None, artists=None):
    """CDs and LPs already in the ledger for the acts on a bill, as
    [{"date", "bill", "venue", "headliner", "items": [(item, signed)], "line"}].
    Shows are chosen as in bring(); those with nothing owned are left out."""
    match, nf = _owned_matcher()
    if artists:
        items = match(artists)
        return [{"date": "", "bill": " / ".join(artists), "venue": "", "headliner": artists[0],
                 "items": items, "line": owned_line(items, artists[0])}] if items else []
    out = []
    for r in _rows(CURRENT):
        day = (r.get("Show Date") or "").strip()
        if show:
            if day != show:
                continue
        elif (r.get("Status") or "").strip() != "upcoming":
            continue
        headliner = (r.get("Artist") or "").strip()
        support = nf.split_support(r.get("Supporting Artist"))
        items = match([headliner] + support)
        if items:
            bill = headliner + (" w/ " + " / ".join(support) if support else "")
            out.append({"date": day, "bill": bill, "venue": (r.get("Venue Name") or "").strip(),
                        "headliner": headliner, "items": items,
                        "line": owned_line(items, headliner)})
    out.sort(key=lambda b: b["date"])
    return out


def bring(show=None, artists=None):
    """Items that could go to a show to be signed, as
    [{"date", "bill", "venue", "items": [(item, via, act, lacks)]}]. `artists` asks about
    named acts; otherwise upcoming shows are read from live_shows_current.tsv,
    all of them or only the night `show` names. Shows with nothing to bring
    are left out."""
    match, nf = _matcher()
    if artists:
        items = match(artists)
        return [{"date": "", "bill": " / ".join(artists), "venue": "", "items": items}] if items else []
    out = []
    for r in _rows(CURRENT):
        day = (r.get("Show Date") or "").strip()
        if show:
            if day != show:
                continue
        elif (r.get("Status") or "").strip() != "upcoming":
            continue
        headliner = (r.get("Artist") or "").strip()
        support = nf.split_support(r.get("Supporting Artist"))
        items = match([headliner] + support)
        if items:
            bill = headliner + (" w/ " + " / ".join(support) if support else "")
            out.append({"date": day, "bill": bill, "venue": (r.get("Venue Name") or "").strip(),
                        "items": items})
    out.sort(key=lambda b: b["date"])
    return out


def approve(show, item_ids):
    """Record items as approved to bring to the show on `show`, one bring.tsv
    row each, and return a line per item. Only an item `bring(show)` lists for
    that night is accepted; one already recorded for it is left as it is."""
    if not ISO_DAY.match(show or ""):
        sys.exit("--approve needs --show YYYY-MM-DD")
    offered = {}
    for b in bring(show):
        for it, via, act, lacks in b["items"]:
            offered[it["item_id"]] = (it, act)
    rows = _read(PLANS, PLAN_COLS) if PLANS.exists() else []
    have = set((r["show_date"], r["item_id"]) for r in rows)
    said = []
    for raw in item_ids:
        item_id = str(raw).strip()
        if item_id not in offered:
            sys.exit("item %s is not an item `bring` lists for the bill on %s; "
                     "see `ledger.py bring --show %s`" % (item_id, show, show))
        it, act = offered[item_id]
        if (show, item_id) in have:
            said.append("item %s already approved for %s" % (item_id, show))
            continue
        rows.append({"show_date": show, "artist": act, "item_id": item_id, "notes": ""})
        have.add((show, item_id))
        said.append("item %s (%s - %s) approved for %s, shown under %s" % (
            item_id, it["artist"], it["title"] or it["kind"], show, act))
    rows.sort(key=lambda r: (r["show_date"], int(r["item_id"])))
    with open(PLANS, "w", encoding="utf-8", newline="") as fh:
        fh.write(_render(rows, PLAN_COLS))
    problems = validate()
    if problems:
        sys.exit("bring.tsv written but `check` now fails:\n" + "\n".join(problems))
    return said


# ── writes ─────────────────────────────────────────────────────────────────

def set_item_photo(item_id, url):
    """Record `url` as the item's photo. Returns a one-line summary."""
    url = (url or "").strip()
    if not re.match(r"^https://\S+$", url):
        sys.exit("a photo link must be an https URL, got %r" % url)
    items, sigs = _all()
    hit = [it for it in items if it["item_id"] == str(item_id).strip()]
    if not hit:
        sys.exit("no item %s in %s" % (item_id, ITEMS.relative_to(REPO_ROOT)))
    hit[0]["photo_ref"] = url
    _save(items, sigs)
    return "item %s (%s - %s) photo recorded" % (
        hit[0]["item_id"], hit[0]["artist"], hit[0]["title"] or hit[0]["kind"])


def add_item(artist, kind, title="", acquired="", paid="?", date="", venue="",
             status="received", photo="", source_key="", notes=""):
    """Append an item with the next number and return that number."""
    items, sigs = _all()
    new_id = str(max([int(it["item_id"]) for it in items] or [0]) + 1)
    items.append({"item_id": new_id, "artist": artist, "title": title, "kind": kind,
                  "acquired": acquired, "paid": paid, "acquired_date": date, "venue": venue,
                  "status": status, "photo_ref": photo, "source_key": source_key, "notes": notes})
    _save(items, sigs)
    return new_id


def add_signature(item_id, signer, attribution="", date="", venue="", photo="",
                  legible="", confidence="high", notes=""):
    """Append a signature to an item. The same signer twice on one item is refused."""
    items, sigs = _all()
    item_id = str(item_id).strip()
    if any(s["item_id"] == item_id and s["signer"].lower() == signer.strip().lower() for s in sigs):
        sys.exit("item %s already has a signature by %s" % (item_id, signer))
    row = {"item_id": item_id, "signer": signer, "attribution": attribution, "show_date": date,
           "venue": venue, "photo_ref": photo, "legible": legible, "confidence": confidence,
           "notes": notes}
    # Keep an item's signatures together: after its last one, else in item order.
    at = max([i for i, s in enumerate(sigs) if s["item_id"] == item_id], default=None)
    if at is None:
        at = max([i for i, s in enumerate(sigs)
                  if s["item_id"].isdigit() and int(s["item_id"]) < int(item_id or 0)], default=-1)
    sigs.insert(at + 1, row)
    _save(items, sigs)


def import_bandcamp(dry_run=False):
    """Append owned Bandcamp rows the ledger lacks. Returns (added, missing):
    the new items, and ledger items whose key is no longer in the export."""
    lines = BANDCAMP.read_text(encoding="utf-8").rstrip("\n").split("\n")
    header = lines[0].split("\t")
    rows = [dict(zip(header, ln.split("\t"))) for ln in lines[1:] if ln]
    items, sigs = _all()
    have = {it["source_key"] for it in items if it["source_key"]}
    next_id = max([int(it["item_id"]) for it in items] or [0]) + 1
    added, exported = [], set()
    for r in rows:
        if (r.get("Source") or "").strip().lower() != "collection":
            continue
        key = (r.get("Key") or "").strip()
        if not key or key == "-":
            sys.exit("bandcamp export: %s / %s has no Key - re-run the export" % (r.get("Artist"), r.get("Item")))
        key = "bandcamp:%s" % key
        exported.add(key)
        if key in have:
            continue
        item_type = (r.get("Item Type") or "").strip().lower()
        notes = [n for n in ((r.get("Note") or "").strip(),) if n and n != "-"]
        if item_type == "package":
            notes.append("Bandcamp merch package (physical item)")
        it = {"item_id": str(next_id), "artist": r["Artist"].strip(), "title": r["Item"].strip(),
              "kind": {"album": "digital-album", "track": "digital-track"}.get(item_type, "other"),
              "acquired": "bandcamp", "paid": "Y", "acquired_date": "", "venue": "",
              "status": "received", "photo_ref": "", "source_key": key, "notes": "; ".join(notes)}
        items.append(it)
        added.append(it)
        have.add(key)
        next_id += 1
    missing = [it for it in items if it["source_key"].startswith("bandcamp:")
               and it["source_key"] not in exported]
    if added and not dry_run:
        _save(items, sigs)
    return added, missing


# ── command line ───────────────────────────────────────────────────────────

def _label(it):
    return "%s %s" % (it["kind"], it["title"]) if it["title"] else it["kind"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate both files; exit 1 on any problem")
    p = sub.add_parser("needs-photo", help="received physical items with no photo link")
    p.add_argument("--since", metavar="DATE", help="only items from this night on (YYYY-MM-DD)")
    p.add_argument("--kind", action="append", help="only this kind; repeatable")
    p.add_argument("--signed", action="store_true", help="only signed items")
    p.add_argument("--markdown", action="store_true", help="a checklist to paste into an issue")
    p.add_argument("--with-unsigned-releases", action="store_true",
                   help="also list unsigned CDs and LPs, which wait for a signature")
    p = sub.add_parser("bring", help="items the acts on an upcoming bill could sign")
    p.add_argument("--show", metavar="DATE", help="only the show on this night (YYYY-MM-DD)")
    p.add_argument("--artist", action="append", help="ask about this act instead; repeatable")
    p.add_argument("--approve", action="append", metavar="ITEM",
                   help="with --show: record this item as approved to bring; repeatable")
    p = sub.add_parser("owned", help="CDs and LPs already owned from the acts on an upcoming bill")
    p.add_argument("--show", metavar="DATE", help="only the show on this night (YYYY-MM-DD)")
    p.add_argument("--artist", action="append", help="ask about this act instead; repeatable")
    p = sub.add_parser("show", help="one item and its signatures")
    p.add_argument("item")
    p = sub.add_parser("set-photo", help="record a photo link on an item")
    p.add_argument("item")
    p.add_argument("url")
    p = sub.add_parser("add", help="append an item with the next number")
    p.add_argument("--artist", required=True)
    p.add_argument("--kind", required=True, choices=KINDS)
    p.add_argument("--title", default="")
    p.add_argument("--acquired", default="", choices=ACQUIRED)
    p.add_argument("--paid", default="?", choices=PAID)
    p.add_argument("--date", default="", help="YYYY, YYYY-MM or YYYY-MM-DD")
    p.add_argument("--venue", default="")
    p.add_argument("--status", default="received", choices=STATUS)
    p.add_argument("--photo", default="")
    p.add_argument("--notes", default="")
    p = sub.add_parser("sign", help="append a signature to an item")
    p.add_argument("item")
    p.add_argument("--signer", required=True)
    p.add_argument("--attribution", default="", help="`of <band>` for a band member")
    p.add_argument("--date", default="")
    p.add_argument("--venue", default="")
    p.add_argument("--photo", default="")
    p.add_argument("--legible", default="")
    p.add_argument("--confidence", default="high", choices=[c for c in CONFIDENCE if c])
    p.add_argument("--notes", default="")
    p = sub.add_parser("import-bandcamp", help="append owned Bandcamp rows the ledger lacks")
    p.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.cmd == "check":
        problems = validate()
        if problems:
            sys.exit("\n".join(problems))
        items, sigs = _all()
        given = sum(1 for it in items if it["status"] == GIVEN_AWAY)
        print("items ledger: %d items%s, %d signatures, clean."
              % (len(items) - given, " (%d more given away)" % given if given else "",
                 len(sigs)))
    elif args.cmd == "needs-photo":
        rows = needs_photo(args.since, args.kind, args.signed, args.with_unsigned_releases)
        for r in rows:
            if args.markdown:
                by = " - signed by %s" % ", ".join(r["signers"]) if r["signers"] else ""
                print("- [ ] item %s: %s, %s (%s)%s" % (r["item_id"], r["artist"], _label(r),
                                                       r["when"] or "no date", by))
            else:
                print("%4s  %-10s  %-28s  %-36s  %s" % (
                    r["item_id"], r["when"] or "-", r["artist"][:28], _label(r)[:36],
                    "signed x%d" % len(r["signers"]) if r["signers"] else ""))
        print("%d item(s) need a photo." % len(rows), file=sys.stderr)
    elif args.cmd == "bring":
        if args.show and args.artist:
            sys.exit("--show and --artist answer different questions; give one")
        if args.approve:
            if args.artist:
                sys.exit("--approve works on a show; give --show, not --artist")
            print("\n".join(approve(args.show, args.approve)))
            return
        bills = bring(args.show, args.artist)
        for b in bills:
            print("  ".join(x for x in (b["date"], b["bill"], "(%s)" % b["venue"] if b["venue"] else "") if x))
            for it, via, act, lacks in b["items"]:
                why = "signed, not yet by %s" % lacks if lacks else "via %s" % via if via else ""
                print(("  %4s  %-26s  %-40s  %s" % (it["item_id"], it["artist"][:26], _label(it)[:40],
                                                    why)).rstrip())
        print("%d bill(s) with items to bring. Choose what to bring by hand; the choice goes on "
              "the calendar event as a `Bring:` line." % len(bills), file=sys.stderr)
    elif args.cmd == "owned":
        if args.show and args.artist:
            sys.exit("--show and --artist answer different questions; give one")
        bills = owned(args.show, args.artist)
        for b in bills:
            print("  ".join(x for x in (b["date"], b["bill"], "(%s)" % b["venue"] if b["venue"] else "") if x))
            for it, is_signed in b["items"]:
                print(("  %4s  %-26s  %-40s  %s" % (it["item_id"], it["artist"][:26], _label(it)[:40],
                                                    "signed" if is_signed else "")).rstrip())
            print("  " + b["line"])
        print("%d bill(s) with a CD or LP already owned. The line goes on the calendar event."
              % len(bills), file=sys.stderr)
    elif args.cmd == "show":
        it = get_item(args.item)
        for k in ITEM_COLS:
            print("%-14s %s" % (k, it[k] or "-"))
        for s in load_signatures().get(it["item_id"], []):
            print("  signed by %s %s  %s %s" % (s["signer"], s["attribution"], s["show_date"] or "-",
                                               s["venue"]))
    elif args.cmd == "set-photo":
        print(set_item_photo(args.item, args.url))
    elif args.cmd == "add":
        new_id = add_item(args.artist, args.kind, args.title, args.acquired, args.paid, args.date,
                          args.venue, args.status, args.photo, "", args.notes)
        print("added item %s" % new_id)
    elif args.cmd == "sign":
        add_signature(args.item, args.signer, args.attribution, args.date, args.venue,
                      args.photo, args.legible, args.confidence, args.notes)
        print("signature by %s added to item %s" % (args.signer, args.item))
    else:
        added, missing = import_bandcamp(args.dry_run)
        for it in added:
            print("%s item %s: %s - %s" % ("would add" if args.dry_run else "added",
                                          it["item_id"], it["artist"], it["title"]))
        for it in missing:
            print("NOTE: item %s (%s - %s) is no longer in the Bandcamp export; left in place"
                  % (it["item_id"], it["artist"], it["title"]))
        print("%d new Bandcamp item(s)." % len(added))


if __name__ == "__main__":
    main()
