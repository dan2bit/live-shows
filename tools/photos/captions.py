#!/usr/bin/env python3
"""
captions.py - find photos with no description, and write descriptions.

The only code in this repo that can change a photo. Everything else in
tools/photos runs on the `photos automation` key, which can classify, collect
and link but never modify; this script writes one field, the description,
with a separate key that holds asset.read and asset.update and nothing else.

    audit    read-only, on the automation key: photos with a blank description
             in an album or on a show night, each with a suggested caption
             built from its artist/ and show/ tags: the venue's Short Name
             from venues.tsv, and `of <band>` / `w/ <act>` where a signature
             log or seen_with.tsv says whose player the person is
    apply    write the descriptions in a file; --dry-run previews on the
             automation key, a real run uses the caption key and reads each
             one back
    verify   check the caption key is present, separate, and narrow

Config: IMMICH_CAPTION_KEY from the environment or tools/photos/.env, beside
IMMICH_API_KEY (see tools/playbooks/IMAGE_SERVER.md -> Caption key). It is
never a GitHub secret and no workflow runs this script.

The apply file is plain text, one photo per line:

    <asset id or /photos/<id> URL> <TAB> <description>

Blank lines and lines starting with # are skipped. `audit --out FILE` writes
one in this shape to edit before applying.

Two guards, each with a flag that has to be typed to get past it:
  - a photo that already has a description is skipped unless --replace
    (which is also the only way to clear one)
  - text that parses as a filing hint (`show 2026-08-25 ...`) is refused
    unless --allow-hint, because show_photos.py files a photo by that text

Every real write appends the previous description to
tools/photos/captions_undo.tsv (gitignored) in the apply-file shape, so
`apply tools/photos/captions_undo.tsv --replace` puts a bad run back.
"""

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _SCRIPT_DIR)

import immich  # noqa: E402
import show_photos as sp  # noqa: E402

CAPTION_KEY_VAR = "IMMICH_CAPTION_KEY"
UNDO_LOG = os.path.join(_SCRIPT_DIR, "captions_undo.tsv")
_ID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


# ── the caption key ───────────────────────────────────────────────────────

def _caption_config():
    """(base url, caption key). The key must exist and must not be the
    automation key under a second name - that would hand every scope the
    automation key has to the one script that writes."""
    immich._load_env_file()
    key = os.environ.get(CAPTION_KEY_VAR, "")
    if not key:
        raise SystemExit(
            f"{CAPTION_KEY_VAR} is not set (environment or tools/photos/.env). "
            "It is the separate caption key; see tools/playbooks/IMAGE_SERVER.md "
            "-> Caption key")
    if key == os.environ.get("IMMICH_API_KEY", ""):
        raise SystemExit(
            f"{CAPTION_KEY_VAR} holds the same value as IMMICH_API_KEY. Create the "
            "separate `photo captions` key (asset.read + asset.update only).")
    url = os.environ.get("IMMICH_URL", immich.DEFAULT_URL).rstrip("/")
    return url, key


def _caption_req(method, path, body=None):
    """One request on the caption key. Returns (status, parsed body or text)
    instead of exiting on an HTTP error: verify needs to see a 403."""
    url, key = _caption_config()
    if immich._SSL_CTX is None:
        immich._SSL_CTX = immich._ssl_context()
    data = None
    headers = {"x-api-key": key, "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url + "/api" + path, data=data,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60, context=immich._SSL_CTX) as resp:
            payload = resp.read()
            return resp.status, (json.loads(payload) if payload else None)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")[:400]
    except urllib.error.URLError as err:
        raise SystemExit(f"cannot reach the image server at {url}: {err.reason}")


def set_description(asset_id, text):
    """Write the description and nothing else. Returns the stored value."""
    status, body = _caption_req("PUT", f"/assets/{asset_id}", {"description": text})
    if status != 200:
        raise SystemExit(f"HTTP {status} writing the description of {asset_id}: {body}")
    return ((body or {}).get("exifInfo") or {}).get("description") or ""


# ── reading ───────────────────────────────────────────────────────────────

def _desc(asset):
    return ((asset.get("exifInfo") or {}).get("description") or "").strip()


def _short_date(iso):
    y, m, d = iso.split("-")
    return f"{int(m)}/{int(d)}/{y[2:]}"


SIGNATURE_LOGS = ("data/show_goals/hat_signatures.tsv",
                  "data/show_goals/book_signatures.tsv",
                  "data/show_goals/item_signatures.tsv")
_ATTRIBUTION_RE = re.compile(r"^(of|w/)\s+\S")


def venue_short(venue_str):
    """The venue as the captions spell it: venues.tsv Short Name, through
    venue_aliases.tsv, else the name as the show row has it (history rows
    carry "Birchmere, Alexandria, VA, USA" - first comma truncates)."""
    raw = (venue_str or "").split(",")[0].strip()
    if not raw:
        return ""
    aliases, display = sp._venue_identity()
    key = sp._venue_key(raw)
    if key in aliases:
        key = sp._venue_key(aliases[key])
    return display.get(key, raw)


def attributions():
    """{artist slug: [(show date, "of <band>" | "w/ <act>")]} from the places
    the library already records whose player someone is.

    The signature logs state it outright. seen_with.tsv does not: a row
    there is someone who played in the headliner's band that night, which
    reads `of <Headliner>` for a member and would be `w/` for a touring
    player - the file cannot tell them apart, so it is the fallback and the
    line is for a person to check."""
    stated, seen = {}, {}
    for path in SIGNATURE_LOGS:
        for row in immich._read_tsv_rows(path):
            who = (row.get("signer") or "").strip()
            attr = (row.get("attribution") or "").strip()
            if who and _ATTRIBUTION_RE.match(attr):
                stated.setdefault(sp._slug(who), []).append(
                    ((row.get("show_date") or "").strip(), attr))
    for row in immich._read_tsv_rows(sp.SEEN_WITH):
        who = (row.get("Seen With") or "").strip()
        band = (row.get("Headliner") or "").strip()
        if who and band:
            seen.setdefault(sp._slug(who), []).append(
                ((row.get("Show Date") or "").strip(), f"of {band}"))
    for slug, rows in seen.items():
        stated.setdefault(slug, rows)   # a signature log wins outright
    return stated


def attribution_for(slug, show, known):
    """The attribution on the show night if there is one, else the most
    recent `of` on file; "" when the library says nothing.

    Only `of` carries to another night. Membership lasts; `w/` records who
    someone was touring with on one date, and an opener who signed `w/` the
    headliner is not that headliner's player at her own show."""
    rows = known.get(slug) or []
    same_night = [a for d, a in rows if d == show]
    if same_night:
        return same_night[0]
    lasting = [(d, a) for d, a in rows if a.startswith("of ")]
    return max(lasting)[1] if lasting else ""


def suggest(asset, hints, described=(), known=None):
    """A starting caption from the photo's own tags, in the wording the
    with-artist album already uses: `Name [of Band] @ Venue M/D/YY`. Returns
    "" when the photo has no artist or no show tag - there is nothing to
    build from.

    Still for a person to edit, never for a blind apply: a player with no
    signature and no seen_with row gets a bare name, and a venue with no
    Short Name gets its full one."""
    tags = [t.get("value") or "" for t in asset.get("tags") or []]
    slugs = [t[len("artist/"):] for t in tags if t.startswith("artist/")]
    shows = sorted(t[len("show/"):] for t in tags if t.startswith("show/"))
    if not slugs or not shows:
        return ""
    known = attributions() if known is None else known
    row = sp.find_show(shows[0])
    # Someone on the bill is there under their own name that night.
    billed = {sp._slug(n) for n in sp.show_bill(row)} if row else set()
    attrs = {s: "" if s in billed else attribution_for(s, shows[0], known)
             for s in slugs}
    # A photo tagged with a member and with the band they are `of` is a
    # photo of the member; the band is already in the attribution.
    bands = {sp._slug(a.split(None, 1)[1]) for a in attrs.values() if a}
    people = [s for s in sorted(slugs) if s not in bands] or sorted(slugs)
    lowered = [d.lower() for d in described]
    parts = []
    for s in people:
        name = sp.artist_album_name(s, hints)
        part = f"{name} {attrs[s]}" if attrs[s] else name
        if len(people) == 1 and any(d.startswith(name.lower()) for d in lowered):
            part += " (again)"
        parts.append(part)
    venue = venue_short(sp.show_venue(row) if row else "")
    where = f" @ {venue}" if venue else ""
    return f"{', '.join(parts)}{where} {_short_date(shows[0])}"


def _find_album(name):
    want = name.strip().lower()
    albums = immich.albums()
    exact = [a for a in albums if (a.get("albumName") or "").strip().lower() == want]
    if exact:
        return exact[0]
    close = [a for a in albums if want in (a.get("albumName") or "").lower()]
    if len(close) == 1:
        return close[0]
    if not close:
        raise SystemExit(f"no album matches {name!r}")
    raise SystemExit(f"{name!r} matches {len(close)} albums: "
                     + ", ".join(sorted(a["albumName"].strip() for a in close)))


def cmd_audit(args):
    if args.album:
        album = _find_album(args.album)
        scope = f"album {album['albumName'].strip()!r}"
        assets = immich.search_metadata(album_id=album["id"], with_exif=True)
    else:
        tag = {t.get("value"): t["id"] for t in immich.tags()}.get(f"show/{args.show}")
        if not tag:
            raise SystemExit(f"no show/{args.show} tag on the server")
        scope = f"show {args.show}"
        assets = immich.search_metadata(tag_id=tag, with_exif=True)
    if args.since:
        assets = [a for a in assets if (a.get("localDateTime") or "") >= args.since]
    blank = sorted((a for a in assets if not _desc(a)),
                   key=lambda a: a.get("localDateTime") or "")
    described = [_desc(a) for a in assets if _desc(a)]
    print(f"{scope}: {len(assets)} photo(s), {len(blank)} with no description")
    if not blank:
        return
    hints = sp._name_hints()
    known = attributions()
    lines = []
    for a in blank:
        text = suggest(immich.asset(a["id"]), hints, described, known)
        when = (a.get("localDateTime") or "")[:10]
        print(f"  {when}  {a['id']}  {text or '(no artist/show tags - write one)'}")
        lines.append(f"{a['id']}\t{text}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("# asset id <TAB> description. Edit, then:\n"
                    f"#   python3 tools/photos/captions.py apply {args.out} --dry-run\n")
            f.write("\n".join(lines) + "\n")
        print(f"\nwrote {args.out} - edit it before applying; suggestions are a start, "
              "not a finished caption")


# ── writing ───────────────────────────────────────────────────────────────

def read_plan(path):
    """[(asset id, description)] from an apply file, in file order."""
    plan, seen = [], set()
    with open(path, encoding="utf-8") as f:
        for n, ln in enumerate(f, 1):
            ln = ln.rstrip("\n")
            if not ln.strip() or ln.lstrip().startswith("#"):
                continue
            ref, _, text = ln.partition("\t")
            m = _ID_RE.search(ref)
            if not m:
                raise SystemExit(f"{path}:{n}: no asset id in {ref!r}")
            aid = m.group(0).lower()
            if aid in seen:
                raise SystemExit(f"{path}:{n}: {aid} appears twice")
            seen.add(aid)
            plan.append((aid, text.strip()))
    return plan


def check(text, current, replace=False, allow_hint=False):
    """Why this write must not happen, or "" when it may."""
    if text == current:
        return "unchanged"
    if current and not replace:
        return "already has a description (pass --replace to overwrite)"
    if text and not allow_hint and sp.parse_hint(text):
        return ("reads as a filing hint, which show_photos.py acts on "
                "(pass --allow-hint if that is the intent)")
    return ""


def cmd_apply(args):
    plan = read_plan(args.file)
    if not plan:
        raise SystemExit(f"{args.file}: nothing to apply")
    if not args.dry_run:
        _caption_config()   # fail before the first read, not after the fifth
    wrote = skipped = 0
    for aid, text in plan:
        current = _desc(immich.asset(aid))
        why = check(text, current, args.replace, args.allow_hint)
        if why:
            skipped += 1
            print(f"skip   {aid}  {why}")
            continue
        print(f"{'would' if args.dry_run else 'write'}  {aid}")
        print(f"         was: {current or '(blank)'}")
        print(f"         now: {text or '(blank)'}")
        if args.dry_run:
            wrote += 1
            continue
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        with open(UNDO_LOG, "a", encoding="utf-8") as f:
            f.write(f"# {stamp} before: {text}\n{aid}\t{current}\n")
        stored = set_description(aid, text)
        if stored.strip() != text:
            raise SystemExit(f"{aid}: the server stored {stored!r}, not what was sent")
        wrote += 1
    verb = "would write" if args.dry_run else "wrote"
    print(f"\n{verb} {wrote}, skipped {skipped}")
    if args.dry_run:
        print("[DRY RUN] nothing written.")


def cmd_verify(args):
    """Present, separate from the automation key, and narrow: a call the
    caption key has no scope for must be refused."""
    _caption_config()
    print(f"{CAPTION_KEY_VAR}: set, and not the automation key")
    status, _ = _caption_req("GET", "/albums")
    if status == 403:
        print("album list refused (403): the key does not reach beyond assets")
    else:
        print(f"WARN: album list returned HTTP {status}; expected 403. This key has "
              "more than asset.read + asset.update - recreate it with those two only.")
    if args.asset:
        status, body = _caption_req("GET", f"/assets/{args.asset}")
        ok = status == 200
        print(f"asset read: HTTP {status}" + ("" if ok else f" - {body}"))
    print("asset.update is only proven by a real write; run apply on one photo.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("audit", help="photos with no description (read-only)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--album", metavar="NAME", help="album name, or a unique part of it")
    g.add_argument("--show", metavar="DATE", help="every photo tagged show/DATE")
    p.add_argument("--since", metavar="DATE", help="only photos taken on or after DATE")
    p.add_argument("--out", metavar="FILE", help="write an apply file to edit")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("apply", help="write the descriptions in FILE")
    p.add_argument("file", metavar="FILE")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--replace", action="store_true",
                   help="overwrite or clear a description that is already there")
    p.add_argument("--allow-hint", action="store_true",
                   help="allow text that show_photos.py reads as a filing hint")
    p.set_defaults(func=cmd_apply)

    p = sub.add_parser("verify", help="check the caption key")
    p.add_argument("--asset", metavar="ID", help="also read this asset with the key")
    p.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
