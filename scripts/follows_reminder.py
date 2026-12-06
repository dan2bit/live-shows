#!/usr/bin/env python3
"""follows_reminder.py - "you added someone, go follow them" (rhbl accounts only).

Compares the working tree against a git ref and reports every artist row ADDED
to tools/research/follows/follows_master.tsv or data/fast_track.tsv since that
ref, with the rhbl platforms still to be followed on:

  - a follows_master add reports whichever of Bandsintown / Seated is not Y
    (Seated is skipped when the row's note says the artist is not on Seated)
  - a fast_track add reports both unless its follows_master row already says Y;
    a fast_track add with no follows_master row is reported as such (the
    pipeline expects fast_track to be a subset of follows_master)

Only the rhbl Bandsintown and Seated accounts are in scope. Songkick is frozen,
Direct Mail is a separate decision, and the dan2bit fan account (Bandcamp
follows, the archived dan2bit Bandsintown list) is personal and never reported.

The mail has three parts, so the follow can be done in one pass:

  1. a "- Artist: platforms" summary line per artist (the workflow counts these
     for its subject line),
  2. per-service link lists: where to sign in as rhbl, and for each artist the
     Bandsintown page (fast_track Tour URL when on file, else a site search
     link) or the Seated notifications page, where the name has to be typed
     into the in-page search - neither platform exposes a search-results URL,
  3. a ready-to-paste prompt for Claude in Chrome that follows the missing
     artists on the rhbl accounts and regenerates the two export files, which
     is what keeps rhbl-bandsintown.tsv / rhbl-seated.tsv and the follows_master
     flags in step.

Prints NOTHING and exits 0 when no rows were added, so the output can feed
notify_email.py unconditionally. A push that only edits existing rows sends
no mail.

    --base REF     the ref to diff against (default: HEAD~1); in the workflow
                   this is github.event.before
    --footer       append the rhbl export ages (from git history), with a
                   STALE marker past STALE_DAYS
"""

import argparse
import csv
import io
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[1]

FOLLOWS_MASTER = "tools/research/follows/follows_master.tsv"
FAST_TRACK = "data/fast_track.tsv"
BIT_EXPORT = "tools/research/follows/rhbl-bandsintown.tsv"
SEATED_EXPORT = "tools/research/follows/rhbl-seated.tsv"
EXPORTS = (BIT_EXPORT, SEATED_EXPORT)
PLATFORMS = ("Bandsintown", "Seated")
BIT_URL = "https://www.bandsintown.com/u/tracked-artists"
SEATED_URL = "https://go.seated.com/notifications"
CANARY = "10,000 Maniacs"   # dan2bit follows them; rhbl must not (scraping_tasks.md)
STALE_DAYS = 30
NOT_ON_SEATED = "not on seated"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout


def rows_at(ref, path):
    """Rows of a TSV at a ref; empty if the file did not exist there."""
    try:
        text = git("show", f"{ref}:{path}")
    except subprocess.CalledProcessError:
        return []
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def rows_now(path):
    p = ROOT / path
    if not p.exists():
        return []
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def added(ref, path):
    before = {r["Artist"] for r in rows_at(ref, path)}
    return [r for r in rows_now(path) if r["Artist"] not in before]


def missing_platforms(fm_row):
    """The rhbl platforms a follows_master row still needs.

    >>> missing_platforms({"Bandsintown": "Y", "Seated": ""})
    ['Seated']
    >>> missing_platforms({"Bandsintown": "", "Seated": "", "Notes": "NOT ON SEATED"})
    ['Bandsintown']
    >>> missing_platforms(None)
    ['Bandsintown', 'Seated']
    """
    row = fm_row or {}
    need = [p for p in PLATFORMS if row.get(p, "").strip() != "Y"]
    if NOT_ON_SEATED in row.get("Notes", "").lower() and "Seated" in need:
        need.remove("Seated")
    return need


def bit_link(name, ft_row):
    """Bandsintown artist page: the fast_track Tour URL when it is a Bandsintown
    page, else a web-search link that lands on the artist page.

    >>> bit_link("A B", {"Tour URL": "https://www.bandsintown.com/a/1-ab"})
    'https://www.bandsintown.com/a/1-ab'
    >>> bit_link("A B", None)
    'https://www.google.com/search?q=site%3Abandsintown.com%2Fa+%22A+B%22'
    """
    url = (ft_row or {}).get("Tour URL", "")
    if "bandsintown.com" in url:
        return url
    return "https://www.google.com/search?q=" + quote_plus(f'site:bandsintown.com/a "{name}"')


def export_count(path):
    """Artist rows in an export (header excluded); None if the file is missing."""
    p = ROOT / path
    if not p.exists():
        return None
    lines = p.read_text(encoding="utf-8").splitlines()
    return len([ln for ln in lines[1:] if ln.strip()])


def export_age(path):
    try:
        out = git("log", "-1", "--format=%cs", "--", path).strip()
        return (date.today() - date.fromisoformat(out)).days if out else None
    except (subprocess.CalledProcessError, ValueError):
        return None


def collect(base):
    """[(artist, [platforms], ft_row_or_None, note)] for every added artist that
    still needs a follow."""
    fm_now = {r["Artist"]: r for r in rows_now(FOLLOWS_MASTER)}
    ft_now = {r["Artist"]: r for r in rows_now(FAST_TRACK)}
    out, seen = [], set()

    for r in added(base, FOLLOWS_MASTER):
        need = missing_platforms(r)
        if need:
            out.append((r["Artist"], need, ft_now.get(r["Artist"]), ""))
        seen.add(r["Artist"])

    for r in added(base, FAST_TRACK):
        name = r["Artist"]
        if name in seen:
            continue
        fm = fm_now.get(name)
        if fm is None:
            out.append((name, list(PLATFORMS), r, "NO follows_master row - add one"))
            continue
        need = missing_platforms(fm)
        if need:
            out.append((name, need, r, ""))
    return out


def chrome_prompt(items):
    """The paste-in prompt for Claude in Chrome, scoped to the platforms needed."""
    bit = [n for n, need, _, _ in items if "Bandsintown" in need]
    seated = [n for n, need, _, _ in items if "Seated" in need]
    steps = ["Work only in the rhbl accounts. If a page is signed in as dan2bit, stop and tell me.",
             "Do not unfollow anyone, change notification settings, or follow anything not listed.", ""]
    n = 0
    if bit:
        n += 1
        before = export_count(BIT_EXPORT)
        steps += [
            f"{n}. Bandsintown ({BIT_URL}). Account gate first: from a bandsintown.com tab page the",
            "   /u/trackedArtists?max=50&cursor=... endpoint to the end. The name "
            f"\"{CANARY}\" must NOT be in the list",
            "   (that is dan2bit) and the count must be about 211 or more. If either fails, stop.",
            "   Then follow (Track) each artist below via the header search, skipping any",
            "   already tracked:",
            *[f"     * {a}" for a in bit],
            "   Re-run the paged loop and save the full list as rhbl-bandsintown.tsv for download:",
            "   one column, header \"Artist\", names as displayed."
            + (f" The committed export has {before} artists; expect that plus the new follows." if before else ""),
            ""]
    if seated:
        n += 1
        before = export_count(SEATED_EXPORT)
        steps += [
            f"{n}. Seated ({SEATED_URL}). Use the page's artist search for each name below and",
            "   follow it (never from \"Recommended for You\"); skip any already in Following.",
            "   If an artist is not on Seated, say so rather than following a lookalike:",
            *[f"     * {a}" for a in seated],
            "   Then read the Following section from the DOM and save the names as",
            "   rhbl-seated.tsv for download: one column, header \"Artist\". The count must equal the",
            "   page's own \"Following (N)\" heading."
            + (f" The committed export has {before} artists." if before else ""),
            ""]
    steps.append(f"{n + 1}. Report per artist: followed / already followed / not found, the before and after")
    steps.append("   counts for each export, and the name of each file you produced.")
    return steps


def render(items, footer):
    out = ["Artists added to the follow ledgers that still need follows on the rhbl accounts.", ""]
    for name, need, ft, note in items:
        tag = " (fast track)" if ft else ""
        extra = f" [{note}]" if note else ""
        out.append(f"- {name}{tag}: {', '.join(need)}{extra}")

    bit = [(n, ft) for n, need, ft, _ in items if "Bandsintown" in need]
    seated = [n for n, need, _, _ in items if "Seated" in need]
    if bit:
        out += ["", f"Bandsintown, signed in as rhbl: {BIT_URL}"]
        out += [f"    {n}: {bit_link(n, ft)}" for n, ft in bit]
    if seated:
        out += ["", f"Seated, signed in as rhbl: {SEATED_URL}",
                "    (type each name into the in-page artist search)"]
        out += [f"    {n}" for n in seated]

    out += ["", "== Prompt for Claude in Chrome (paste as-is) ==", ""]
    out += chrome_prompt(items)
    out += ["", "== After the follows ==", "",
            "Bring the exported file(s) back to a live-shows session: they overwrite",
            "tools/research/follows/rhbl-*.tsv (export date in the commit message), the",
            "follows_master flags go to Y, and reconcile_follows.py should then come back empty.",
            "Do the flags and the exports in one pass; flags set ahead of a fresh export show",
            "up as \"flagged Y, not followed\" drift in the next mail."]

    if footer:
        out.append("")
        for path in EXPORTS:
            days = export_age(path)
            label = Path(path).stem.replace("rhbl-", "")
            if days is None:
                out.append(f"{label} export: age unknown")
            else:
                stale = f"  STALE (over {STALE_DAYS} days) - refresh it" if days > STALE_DAYS else ""
                out.append(f"{label} export: {days} days old{stale}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default="HEAD~1")
    ap.add_argument("--footer", action="store_true")
    args = ap.parse_args()

    items = collect(args.base)
    if not items:
        return 0
    print("\n".join(render(items, args.footer)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
