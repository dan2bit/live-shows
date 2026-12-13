---
name: watch-manager
description: Add, retire, or force-check a page watch in the daily page-watch system (tools/watch/watches.tsv) - the headless replacement for the retired changedetection pod. Use when Dan says "watch <url>", "add a watch for <artist/venue>", "stop watching X", "retire the X watch", "check the X watch now", or asks what's being watched. Also use when Dan marks a new favorite (data/artist_favorites.tsv) or adds a fast-track artist (data/fast_track.tsv): assess whether a watcher fits (see "Coverage rule"). Do NOT use for the inbox routines (that's live-shows-inbox) or for one-off page lookups Dan isn't asking to watch repeatedly.
---

# Watch Manager - add, retire, and force-check page watches

`tools/watch/watches.tsv` in `dan2bit/live-shows` is the registry; `watch_diff.py`
and `extractors.py` in the same directory are the engine. `.github/workflows/
daily-page-watch.yml` runs it once a day, and each row's own `check_every_days`
decides whether it's actually fetched that day. Full design rationale, including
why this replaced the changedetection pod, is in the issue that opened it -
search `label:watch-alert` mail or `docs/ISSUE_LOG.md` if the history is needed.

## The constraint that governs every add (read this before proposing a URL)

**Nothing in this registry may need a browser to render.** The changedetection
pod was retired specifically because interactive Claude-for-Chrome or Desktop
reads a page fine - real browser session, no bot check - but the same page
checked unattended (no session, no browser) hits 403s or crashes outright.
Surfaces confirmed to work headless, as of 2026-10-03 (15 rows): InstantSeats
(Blues Alley); server-rendered venue calendars on WordPress Eventbrite plugins
(Hub City Vinyl, Collective Encore - each needs an extractor); server-rendered
artist tour pages (Nikki Hill, Beth Hart, and Bandzoogle sites such as Angelique
Francis and Kat Riggins); the Seated tour API (`cdn.seated.com/api/tour/<id>`,
where `<id>` is the `data-artist-id` in the site's `widget.seated.com` embed -
Danielle Ponder, Miko Marks); and Bandsintown's public events endpoint
(`rest.bandsintown.com/artists/<id_NNN or name>/events?app_id=js_<domain>`),
which is what a Bandsintown widget or Squarespace's built-in Tour Dates block
(`sqs-block-tourdates`) fetches in the browser (Sugaray Rayford, Grace Bowers,
Garret T. Willie). The BIT endpoint is public and unpersonalised - it is NOT the
rhbl recommends view, which still needs the logged-in Chrome session.
Surfaces confirmed NOT watchable: a page whose shows are only an image (JV's -
watched coarsely via `image_urls`), and any site whose robots.txt names AI
agents with Disallow (Bethesda Theater) - honored, not worked around.

A row on either API names its extractor in the registry (`seated_events` or
`bandsintown_events`). Without one the response is diffed as a single line, so
every change, even an event simply passing, prints the whole document twice. With
one the diff is per event, a date that has passed dropping off the list is not
mailed, and a DC, MD or VA date is flagged in the mail and named in the subject.
Switching an existing row to an extractor changes its snapshot format, so convert
the stored snapshot in the same commit (run the extractor over the old snapshot's
text) or the first run mails every event as new.

**Before proposing a row, test-fetch the candidate URL with a plain HTTP
fetch** (the `web_fetch` tool if the URL already appears in this conversation
or a search result; otherwise `web_search` for it first) or, from Desktop
Claude, `curl`. If the fetched content is empty, boilerplate-only, or
obviously missing the real listing (a JS-shell page that only renders client
side), **stop and say so plainly** - this candidate cannot be a daily CI watch.
Offer instead: the existing monthly interactive-Chrome pass, or looking for a
lower-JS surface for the same information (a venue's own ticketing platform is
often more scrapeable than its marketing site - that is precisely the InstantSeats
pattern). Do not add a row on the hope that it might work; a row that fails
silently every day is worse than not watching the page at all.

## Step 1 - Gather what the row needs

- **URL** - from Dan, or found via search if he names an artist/venue instead.
- **kind** - `artist` (a single-subject tour/shows page - any change on it is
  relevant by construction, mails on any diff) or `venue` (a multi-act listings
  page - needs an extractor, see Step 2). Ask if it's ambiguous from the page
  itself.
- **check_every_days** - ask, or default to 1 for anything Dan is actively
  waiting on (an on-sale countdown, the way this project's earlier one-shot
  watches worked), wider (5-7) for a passive general-interest page.
- **ignore_contains** - only matters for `artist` kind (raw text diff); look at
  the fetched page for obvious boilerplate that would otherwise churn every
  check (nav menus, a cookie banner, a "last updated" timestamp) and propose a
  `|`-separated list of substrings to drop. Leave `-` if nothing stands out.

## Step 2 - `venue` kind: draft an extractor together

A `venue`-kind page needs a function in `tools/watch/extractors.py` that turns
the fetched page into `{"date": "YYYY-MM-DD", "title": str, "status": str}`
records - see `blues_alley()` there for the pattern (day-of-week / date anchor,
walk visible lines via the shared `visible_lines()` helper, close each block on
a reliable boilerplate marker). Do this now, with the real fetched content in
hand, not from a template - every listings page's markup differs. If the site
labels its own off-profile categories the way Blues Alley does ("... Jazz
Series"), add an `offprofile(title)` function too; it's optional and only
saves an API call, so skip it if nothing about the source makes an obvious
free pre-filter.

Sanity-check the draft against the actual fetched page by hand before
proposing the row - count the events a human would see and compare to what
the function extracts. A mismatch here is the single most likely bug class in
this system.

## Step 3 - Propose, confirm, commit

Show the complete proposed `watches.tsv` row and (for `venue` kind) the
extractor function, exactly as they will be committed. Wait for Dan's explicit
go-ahead - same confirmation gate as `item-log` and every other write in this
project. Then:

1. Fetch fresh SHAs for `tools/watch/watches.tsv` and, if touched,
   `tools/watch/extractors.py`.
2. Append the row (`watches.tsv`, `staging`) - `last_checked` starts as `-`.
3. If `venue` kind, commit the extractor addition (`extractors.py`, `staging`).
4. **Do not fabricate a baseline snapshot.** Leave `tools/watch/snapshots/`
   alone; the first real CI run seeds it from a genuine live fetch and
   correctly sends no mail for that first run (nothing to diff against yet).
   A hand-written fake baseline risks the next real run reporting bogus
   "changes" that are really just a guess being wrong.

## Coverage rule - every favorite and fast-track artist gets assessed

An artist is worth watching the moment Dan marks them a favorite (a row in
`data/artist_favorites.tsv`, written by the star in the page) or puts them on the
fast-track list (`data/fast_track.tsv`). Each one gets a single watcher
assessment that ends in a proposed row or a stated reason there is none. As of
2026-12-12 every favorite and every fast-track artist has an active row; keep it
that way. Run the assessment when Dan says he marked or added one, when triage
check 2c.5 (live-shows-inbox) finds one with no watch row, or when he promotes a
researched artist to the fast-track list.

1. **Skip if a row exists.** Active: done. Inactive: Dan retired it on purpose
   (read its `notes`); mention that and stop unless he asks to turn it back on.
2. **Find the band's real site.** Verify the page is the band before trusting it:
   `southernavenue.com` is a clothing store, the band is `southernavenuemusic.com`.
   For a fast-track artist, start from the row's `Tour URL` column.
3. **Pick the source, cheapest first.** (a) A server-rendered tour page (Bandzoogle
   and similar): an `artist` row with no extractor. (b) A Seated embed
   (`widget.seated.com`, `data-artist-id`): `seated_events`. (c) Bandsintown:
   a Squarespace Tour Dates block (`sqs-block-tourdates`, `artistId` `ID_<n>`), a
   `widgetv3.bandsintown.com` widget on a Shopify or Wix page, or the id in the
   artist's `bandsintown.com/a/<id>-<name>` page address: `bandsintown_events` on
   `rest.bandsintown.com/artists/id_<n>/events?app_id=js_<the band's own domain>`
   (a name works in place of the id when it resolves to the right artist). A
   Wix or Shopify page that only hosts the widget is not watchable itself; its
   Bandsintown feed is.
4. **Test the exact URL, then the extractor.** The cloud container's allowlist
   blocks these hosts, so fetch from the Mac (osascript `curl`), save the
   response, and run the real extractor over it: the extracted count must equal
   the raw event count. Report the counts, any DC, MD or VA date, and the
   nearest date to Falls Church.
5. **If nothing passes** (image-only schedule, JS-only page with no feed, a
   robots.txt that disallows AI agents), say so plainly, add no row, and leave the
   artist on the monthly Chrome pass.
6. **Propose the row** per Step 3 and wait for Dan's go-ahead. Name it
   `<Artist> - Tour (Bandsintown API)` (or the matching source label), with the
   artist's name first as spelled in the favorites or fast-track file, punctuation
   aside: check 2c.5 matches on that. Cadence 1. Put the source, the test date and
   counts, and `Favorite` or `Fast track` in `notes`.

A watcher and the fast-track entry are independent. The purchase reconcile
drops a bought artist from the fast-track list but leaves `watches.tsv` alone;
retiring the watcher is triage check 2c.4, on Dan's yes.

## Retiring a watch

Locate the row by name or slug, confirm with Dan, then:
- **Soft retire (default, reversible):** flip `active` to `N`. History and the
  snapshot stay in place; the row simply stops being checked.
- **Hard delete (only on explicit request):** remove the row from
  `watches.tsv` and delete its snapshot file(s) under `tools/watch/snapshots/`.

Either way: fresh SHA, confirm before committing, `staging`.

## Force-checking a site now, off its normal cadence

Two paths, and either is fine to offer:
- **Via CI:** `daily-page-watch.yml` takes a `force` input
  (`workflow_dispatch`) - Dan can trigger it from the Actions tab with the
  slug, which runs the exact same engine that runs daily.
- **In this session, right now:** if Claude has `bash_tool` (Desktop, or a
  Cowork-style environment), clone/fetch the relevant files and run
  `python3 tools/watch/watch_diff.py --force <slug>` directly - this is
  genuinely the same engine, not a simulation, and is a reasonable way to
  calibrate a brand-new extractor against live content before the first real
  CI run. It still needs the six tracking files and `score_candidates.py`'s
  dependencies present to fully exercise relevance scoring; without
  `LASTFM_API_KEY` set it degrades to cache-only scoring, same as CI would
  with the secret unset.

## What this skill is not for

- The six inbox routines (ticket receipts, show notes, alerts, etc.) - that's
  `live-shows-inbox`.
- A one-off "what does this page say right now" question Dan isn't asking to
  track repeatedly - just fetch and answer directly, no registry involved.
- Anything that needs a login, a personalized view, or a JS-rendered SPA shell
  to show real content - per the constraint at the top, that stays on the
  monthly interactive-Chrome pass, permanently, not as a "try it and see."
