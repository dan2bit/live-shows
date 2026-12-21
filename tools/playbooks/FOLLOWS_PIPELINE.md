# FOLLOWS_PIPELINE.md

How the three follow ledgers relate, the invariants that keep them honest, and
what a promotion writes. The write mechanics (branches, SHAs, ASCII punctuation)
are in `DATA_WRITE_PROTOCOLS.md`; the monthly reconcile is Workflow 1-B in
`ANALYSIS_WORKFLOWS.md`; the export procedures are in `../research/web-src/scraping_tasks.md`.

## The ledgers

Three ledgers, one direction of travel:

| Ledger | Meaning | Followed on platforms? |
|---|---|---|
| `tools/research/follows/new_artist_research.tsv` (NAR) | precursor set - candidates under research | **never** |
| `tools/research/follows/follows_master.tsv` | approved to follow; the platform flags say where | yes, as flagged |
| `data/fast_track.tsv` | pre-authorised buy; jumps the queue | yes, both platforms - **and a daily `tools/watch/watches.tsv` row on the tour page** (`DATA_WRITE_PROTOCOLS.md → fast_track.tsv protocol → Adding a row`) |

Songkick is frozen: the `follows_master` flag is historical and is never reconciled.

Bandcamp is the one platform followed from **dan2bit**, not rhbl. That account holds
Dan's purchases, so playlists and the collection have to live there too. Its
`follows_master` flag (`Bandcamp`, Y/blank) is reconciled against
`tools/research/follows/dan2bit-bandcamp.tsv`. Only in one direction: dan2bit also
follows family, friends and off-profile acts, so a Bandcamp follow with no
`follows_master` row is noise, not drift. Only export rows of Kind `artist` count.
Labels feed the label rosters, not the ledgers. A `Bandcamp` flag is only possible for
an artist who has a Bandcamp page of their own, so a blank flag is not a to-do.

## Invariants

Checked by `tools/research/reconcile_follows.py`. Invariants 1-3 need only the
repo and also run advisory in `data-hygiene.yml`; invariant 4 needs the committed
platform exports.

1. NAR ∩ `follows_master` = ∅. A row leaves NAR on promotion or rejection.
2. NAR ∩ `artists.tsv` = ∅. Seen live means a `follows_master` decision, not research. `prune_potentials.py` enforces this with the repo's name normalization and alias map, so band-name variants do not slip through.
3. `fast_track` ⊂ `follows_master`. Tier is **not** constrained - fast track means a strong buy, not automatically Strong tier.
4. Every artist the rhbl account follows on Bandsintown or Seated has a `follows_master` row, and every row flagged Y is actually followed (for Bandcamp, only the second half - see above). NAR gets no platform columns; a followed artist with only a NAR row is drift, resolved by promoting or unfollowing.
5. `NOT ON SEATED` / `not on Seated service` in a `follows_master` note marks an expected gap, never drift. A note that says so for an artist who is in fact followed is a note to fix.
6. Every `fast_track` row has an active `watches.tsv` row (`kind artist`, `check_every_days 1`). Not yet checked by `reconcile_follows.py` - as of 2026-10-03 all ten fast-track artists are watched; a new fast-track row without a watch is drift until the check exists.

## Promotion: delete on promotion, with a condensed carry-over

No tombstones. The NAR row is removed and three tokens survive into the
`follows_master` `Notes` column, semicolon-separated, each optional:

| Token | From | Example |
|---|---|---|
| `src: <short source>` | NAR `Signal` / `Source` - **always written** | `src: BMA 2026 nominee`, `src: Gnoosic ex.8`, `src: Joe Murphy` |
| `tour: <shape>` | NAR `USA Touring` + touring remarks | `tour: festivals + cruises, rare solo US dates` |
| free remark | venue-shape / hat / format only | `Birchmere-shaped`, `hat eligible`, `trio format` |

`src:` matters beyond the artist: the taste profile weights curated sources by
hit rate, which is only computable if each follow records where it came from.
Bio prose is re-derivable and is dropped. Prune-generated `pending-review` rows
are deleted on resolution with nothing carried; a standing-policy reason found
in one moves to the taste profile once, not per artist.

Every promotion also:

- adds a `data/show_goals/hat_eligibility.tsv` row for the artist if absent (see the hat protocol in `DATA_WRITE_PROTOCOLS.md`)
- adds a `data/recommend_aliases.tsv` row when the platform display name differs from the ledger name - never a hand edit of the platform export, which is evidence of what the account follows

## Promotion triggers

A ticket purchase is enough signal on its own: when Dan buys a ticket for an artist
who has a NAR row, promote them to `follows_master` in the same pass that records
the purchase (Routine 1). Default tier is Medium unless the NAR row proposes another.

## NAR upkeep cadence

NAR has two exits, promotion and decline, and both delete the row (no tombstones,
no archive file). Two recurring calendar events and a standing listening packet keep
rows from piling up:

- **Monthly research tranche** (third Saturday), in two parts:
  1. **Desk triage of every row added since the last run** (recent inflow is about
     25-30 a month). Claude fills the blank cells (Official Site, Bandcamp, USA
     Touring, Most Recent Release) and suggests keep or decline from touring
     footprint, release recency and the taste profile. Dan approves the declines
     as a batch.
  2. **Thin-row catch-up**: about 15 older rows a month that still lack touring or
     release info, or say "research needed", get the same treatment until none are
     left.
- **Listening packet** - not tied to the calendar. One evergreen Spotify playlist,
  **NAR Listening Packet** (`https://open.spotify.com/playlist/1dDPq5LDxrxrThvWoxre2k`),
  refilled in place: when Dan has given a verdict on every artist in the current set,
  Claude applies the verdicts, removes the tracks and fills the next set. There is no
  playlist per month and no archive playlist.
  - **Size:** about 75 minutes of music (roughly 6-8 artists) - up to 3 tracks for a
    prolific artist with a discography, 1-2 for an emerging artist.
  - **Order:** any artist Dan has flagged to hear first, then Bandcamp wishlist rows,
    then `active` rows with the oldest `reviewed` date, then the strongest
    `pending-review` signals.
  - **Writeup:** every refill rewrites `tools/research/nar_listening_packet.md` and
    commits it: the set, why each artist is in it, the Bandcamp page and Spotify
    artist link with the chosen tracks, the tour page or Bandsintown page with any
    DMV dates, and the Last.fm similar-artists list with the ones already in
    `follows_master` marked. The file describes the current set only; earlier sets
    are in its git history. The playlist description names the current set too.
  - **Verdicts:** Dan listens and rules per artist: promote, keep (Claude stamps
    `reviewed <date>` in `Source`), or decline.
  - **Owned music is not packeted:** a `bandcamp-collection` row (or any artist whose
    music Dan has already bought) is skipped, since he has already heard it. Purchase
    is the strongest NAR signal there is, so Claude researches such a row in the
    tranche like any other and puts a promote, keep or decline suggestion in the
    tranche report for Dan to rule on without a listen. A wishlist row is not a
    purchase and is still packeted.
- **Quarterly decline review** (with the Festivals & Awards research event, first
  Tuesday of Jan / Apr / Jul / Oct). Claude lists every `pending-review` row whose
  newest signal is more than 90 days old and every `active` row whose newest
  `reviewed` date or signal is more than 90 days old, each with a keep or decline
  suggestion. Dan rules; declined rows are deleted.

Every `active` row must carry a date in `Source` or `Signal` so the 90-day rule can
see it; a row without one gets `reviewed <date>` the first time it is looked at.

## NAR columns

```
Artist | Signal | Proposed Tier | Genre | Official Site | Bandcamp | Overview & Niche | USA Touring | Most Recent Release | Status | Source
```

`Proposed Tier` holds a tier word (Strong / Medium-Strong / Medium / Lower / Legacy)
or nothing; `Genre` holds the free-text kind of act. They were one column until
2026-09, which is why older rows have one or the other. `Status` is `active`
(under research) or `pending-review` (auto-created by the prune path, unresearched).
`Signal` values `bandcamp-collection` and `bandcamp-wishlist` mark a row that came
from Dan's own Bandcamp purchases or wishlist (`dan2bit-bandcamp-collection.tsv`).
A purchase is the stronger signal of the two, and it exempts the row from the listening packet (see **NAR upkeep cadence**).
`Bandcamp` holds the artist's own Bandcamp page if one was found during research.
It is a candidate, not a verified value: when the artist later gets an `artists.tsv`
row, the value is validated and copied into `Bandcamp URL` (see **Bandcamp URL
upkeep** in `EMAIL_WORKFLOWS.md`).

## Reminder and reconcile

`follows-watch.yml` mails `[follows] N new - add to BIT/Seated` on any push to
`main` that adds a `follows_master` or `fast_track` row (`scripts/follows_reminder.py`).
Seated is skipped for a row whose note says `NOT ON SEATED`; Bandcamp is listed (as a
dan2bit follow, link only) when `artists.tsv` has the artist's own page. The mail
carries three things: a summary line per artist, per-service link lists, and a
paste-in **Claude in Chrome prompt** that follows the missing artists on Bandsintown
and Seated and regenerates `rhbl-bandsintown.tsv` / `rhbl-seated.tsv`.

The loop, in order:

1. Paste the prompt into Claude in Chrome.
2. Bring the exported file(s) back to a live-shows session. One commit pass writes the
   exports (export date in the message) and sets the `follows_master` flags to Y.
3. `reconcile_follows.py` should come back empty. Flags set ahead of a fresh export
   show up as `flagged Y, not followed` in the next drift mail, so do both together.

Between exports the mail footer shows the export ages and marks anything over 30 days
`STALE`.
