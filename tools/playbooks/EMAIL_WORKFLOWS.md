# EMAIL_WORKFLOWS.md

Six standing routines for processing emails from the **redhat.bootlegs@gmail.com** inbox.
None are automatic — trigger each by starting a new conversation in this project.

**Authority map:**

| Topic | File |
|---|---|
| File write rules, commit targets, TSV protocols | `DATA_WRITE_PROTOCOLS.md` |
| Calendar event construction (how) | `CALENDAR_WORKFLOWS.md` |
| Gmail label setup, filter config, mailing list management | `EMAIL_SETUP.md` |
| Branch pipeline, CI, PR strategy | `docs/AGENTIC_WORKFLOWS.md` |

---

## Step 0 — Pre-Flight MANDATORY

**This step runs before every routine invocation, without exception. If any part
fails, stop immediately — do not proceed.**

### 0a — Time calibration

**The `time:get_current_time` MCP tool is no longer supported — do not call it, and do
not treat its absence as a session-availability problem to route around.** Establish
today's date via the **`current-date` skill**
(`/mnt/skills/user/current-date/SKILL.md`): read a real clock (shell
`TZ=America/New_York date '+%Y-%m-%d %A %H:%M %Z'`, or the skill's Python/JavaScript
equivalents) rather than trusting context or memory. If no clock is reachable in the
session, the skill's fallback is to ask Dan directly for today's date — never guess and
never fall back to a date implied by conversation context. Never rely on the model's
internal knowledge of the current date.

Use the resulting date for all date pruning decisions, activity log subjects, calendar
availability checks, and "days until / since" calculations.

### 0b — Fetch live context

Fetch both files and hold them in context for the full session:

1. `data/live_shows_current.tsv` — extract all upcoming rows: artist, date, venue
2. `data/live_shows_potential.tsv` — extract all rows: artist, date, decision

**If Step 0a's clock reading fails (per the skill's fallback), or if either file fetch
fails, stop immediately.** These two files drive duplicate suppression (Routines 3–5)
and date pruning (Routine 3).

### 0c — Blank doors-time sweep

From the upcoming rows fetched in 0b, list every show inside the next **14 days**
whose `Doors Time` is `-`, and resolve each per the **Doors Time Rule** below
(look it up, update the row and the calendar event). Report the result at the top of
the session, before any routine output. A **GA show inside 7 days** with a blank doors
time is a must-fix: resolve it first, or tell Dan plainly that the venue has not
published one. Never pass over it silently.

In the same pass, list every upcoming show inside the next **30 days** whose
`Venue Event URL` is `-` or a generic page (see the **Event URL Rule** below). Try to
find the event page; if you can't, list the show for Dan with the best link available.
Report this after the doors list. It is a reminder, not a blocker.

---

## Gmail Label System

| Label | Applied by | Searched by |
|---|---|---|
| `ticket-receipt` | Gmail filter (from dan2bit, subject contains order/ticket keywords) | Routine 1 |
| `show-notes` | Dan manually | Routine 2 |
| `ticket-alert` | Dan manually or Gmail filter | Routine 3 |
| `artist-mail` | Gmail filter (artist newsletter senders) | Routine 4 |
| `artist-follow` | Gmail filter (BIT/Songkick) or manual | Routine 5 |
| `ticket-sold` | Gmail filter (forwards from dan2bit@gmail.com with `sold` in subject — covers AXS resales, StubHub, Ticketmaster resales) | Routine 6 |
| `hftb-diff` | Gmail filter (from `alerts@redhat-bootlegs.net`, subject starts `[hftb]`) | Routine 7 |
| `show-reminders` | Gmail filter (from `alerts@redhat-bootlegs.net`, subject starts `[potentials]`) | Routine 8 |
| `releases-digest` | Gmail filter (from `alerts@redhat-bootlegs.net`, subject starts `[releases]`) | Routine 4 |
| `watch-alert` | Gmail filter — needs a check/update; see Routine 9 | Routine 9 |
| `bandcamp` | Gmail filter on redhat.bootlegs (`from:bandcamp.com`), fed by a dan2bit filter that forwards `from:bandcamp.com` | Routine 10 |
| `processed` | Claude at end of each routine | All routines (excluded via `-label:processed`) |

**Label IDs:**
- `processed` = `Label_421272830174798850`
- `ticket-alert` = `Label_8111132848568068688`
- `show-notes` = `Label_4852367418911615829`
- `ticket-receipt` = `Label_8008139800288276097`
- `hftb-diff` = `Label_6917329658463339331`
- `show-reminders` = `Label_6890844345333686816`
- `releases-digest` = `Label_1`
- `watch-alert` = `Label_4414465393540001960`
- `bandcamp` = `Label_2`

**Search patterns:**

| Routine | Search query |
|---|---|
| 1 — Ticket purchase | `label:ticket-receipt -label:processed` |
| 2 — Post-show notes | `label:show-notes -label:processed` |
| 3 — On-sale alert | `label:ticket-alert -label:processed` |
| 4 — Artist newsletter | `label:artist-mail -label:processed` (also `label:releases-digest -label:processed`, see Routine 4) |
| 5 — Artist follow / signup | `label:artist-follow -label:processed` |
| 6 — Ticket sold | `label:ticket-sold -label:processed` |
| 7 — Weekly HFTB diff | `label:hftb-diff -label:processed` |
| 8 — Show reminders | `label:show-reminders -label:processed` |
| 9 — Page watch alert | `label:watch-alert -label:processed` |
| 10 — Bandcamp mail | `label:bandcamp -label:processed` (also `from:bandcamp.com -label:bandcamp -label:processed`, see Routine 10) |

---

## Processed Label Protocol

Apply `processed` (`Label_421272830174798850`) via `Gmail:label_thread` at the end of
each routine, after the activity log draft is written. No manual confirmation required —
labeling is part of routine completion.

**Exception — Routine 5 pure reminders:** Apply `processed` directly without a log draft.

**Never apply `processed` speculatively** to threads from future routines not yet run.

---

## Draft Activity Log

**Mandatory. Created at the end of every routine invocation without exception.**

Subject format: `[LOG] Routine N — [brief descriptor] — YYYY-MM-DD`

Examples:
- `[LOG] Routine 1 — Gov't Mule ticket — 2026-06-03`
- `[LOG] Routine 2 — Vanessa Collier post-show — 2026-05-09`
- `[LOG] Routine 3 — Birchmere / Wolf Trap / Hub City newsletters — 2026-06-03`
- `[LOG] Routine 4 — Danielle Nicole / Galactic / Southern Avenue — 2026-06-03`
- `[LOG] Routine 5 — Kingsley Flood BIT alert — 2026-01-15`
- `[LOG] Routine 6 — TMBG StubHub sale — 2026-06-28`

Search all logs: `subject:[LOG]`

Body includes: which email(s) processed, every action taken (TSV rows added/removed,
calendar events, recommendations), skipped items and why, manual follow-up items.

**Private repo unreachable?** The public half still goes ahead and the owed private
writes are carried in this draft, with `[PRIVATE-PENDING]` added to the subject. A
session that can reach the private repo searches drafts for `subject:PRIVATE-PENDING`
at start and applies them. Full procedure:
**`DATA_WRITE_PROTOCOLS.md` → When the private repo is unreachable**.

One draft per routine invocation. If draft creation fails, the summary stays in
conversation. Pure reminder emails (Routine 5) require no log draft.

---

## Calendar Availability Rule

**A date is unavailable if it has a timed show event OR an all-day `NO SHOWS` block.**
Always query the calendar for both before any recommendation or potentials write.

All calendar mechanics — event titles, descriptions, locations, reminders, the NO SHOWS
block spec, and the on-sale event format — live in **`CALENDAR_WORKFLOWS.md`**. The
routines below decide **when** an event is created; see that file for **how**.

Key carry-overs:
- Never update calendar events for past shows.
- Prev/Next Show belongs in `live_shows_potential.tsv` only — never in calendar events.
- Confirm before creating a calendar event for an unpurchased show.

---

## Doors Time Rule

**A blank doors time is never ignored.** For a GA show it is a must-have: the calendar
event starts at doors open, because doors is when Dan has to be there to get a spot.
The rule gets stricter as the show date gets closer.

**What counts as GA here.** It depends on the ticket, not on the `Seat Type` column
alone. A ticket with **no assigned seat** counts as GA, including first-come seating
such as "GA Seated", "ADV GA Gold Seated", or Birchmere GA tables. A ticket that names
a specific seat or table (`Sec / Row / Seat`, `Table 103, Seat 1`, or a premium-seating
add-on such as "Table C, Seat 2") is **reserved**, even when the row says `GA`. Read the
seat info in the receipt or in `current_private.tsv` to decide.

**Calendar event start time:**
- **GA:** the event **must** start at the doors time, with
  `Doors: [time] / Show: [time]` in the description.
- **Reserved seat:** starting at doors is fine. Starting at show time is also
  acceptable, but then the description must open with `Doors [time] / Show [time]`
  so the doors time is never hidden.
- **End time:** keep the existing end time, or about 3 hours after show time.

**Where to find the doors time,** in this order:
1. The receipt or ticket email.
2. The `Venue Event URL` on the row. Union Stage Presents, 930.com and theatlantis.com
   pages usually list Doors and Show.
3. The venue defaults table (Routine 1 Step 2) and `venues.tsv`.
4. The venue's own calendar page or social posts.

If none of these gives a time, record `-` in the row and say why in the public Notes
(e.g. "Doors time not published"). Re-check it in every pre-flight (Step 0c).

**Escalation by proximity:**

| Days to show | Blank doors on a GA show | Blank doors on a reserved show |
|---|---|---|
| more than 14 | look up at purchase; flag in the log if unpublished | look up at purchase; note in the log |
| 14 or fewer | resolve in pre-flight 0c; tell Dan if still unpublished | resolve in pre-flight 0c |
| 7 or fewer | **must-fix**: resolve first, or tell Dan explicitly at the top of the session | resolve; tell Dan if still unpublished |

**Writing the fix.** When a doors time is found:
- Update `Doors Time` in `data/live_shows_current.tsv` (public, `staging`).
- Update the calendar event: for GA, move the event start to doors; for any ticket,
  add or refresh the `Doors / Show` line in the description.
- Do both in the same pass. One without the other is an incomplete fix.

---

## Event URL Rule

**Every show row should link to its own event page.** The event page is how a show
gets tracked after it's bought: doors and set times, opener changes, reschedules,
and the page the calendar event points back to. A link to a whole venue calendar is a
placeholder, not an event URL.

**Specific vs generic.** A URL is **specific** when its path names this one event: an
event slug or ID (`/events/robert-jon-the-wreck/`, `/e/sadurn/`,
`/events/detail/event-1626548`, a Ticketmaster `/event/<ID>`, an Eventim
`/event/<name>/<number>`). It is **generic** when it is a site root or a listing page:
`birchmere.com`, `/calendar/`, `/shows`, `/events/`, `/upcoming`, a bare
`axs.com`. An Eventim link with no trailing event number is generic (it doesn't
resolve to the show).

**Which column matters when:**

| File | Most important | Also fill when found |
|---|---|---|
| `live_shows_potential.tsv` | `Purchase URL`: where the ticket is bought | `Event URL`: the venue's own page for the show |
| `live_shows_current.tsv` | `Venue Event URL`: the event page, for tracking | (the purchase link is no longer needed) |

The site's 🎟 bought modal copies a potentials row's `Event URL` (falling back to
`Purchase URL`) into the new current row's `Venue Event URL`. So an event URL
captured when the potentials row is written is the cheapest one to get: it flows
through to the purchase with no extra step.
Caveat: the modal treats a literal `-` in `Event URL` as a value, so a row with
`Event URL` = `-` and a real `Purchase URL` carries `-` into the current row. Fix
the current row by hand after an in-page purchase like that, until the modal is
changed to skip `-`.

**Where to find it,** in this order:
1. A link in the email being processed (receipt, newsletter, artist alert). Resolve
   tracking or redirect links to the real page.
2. The venue's URL patterns (`venues.tsv` -> `Event URL Pattern` and
   `Purchase URL Pattern`). Build or search for the page that fits the pattern - a
   site-restricted search on the venue's domain usually finds it. Union Stage
   Presents pages (`unionstagepresents.com/shows/<artist-slug>-<d>-<mon>`) are both
   the event page and the ticket path.
3. The venue calendar (`venues.tsv` -> `Venue Event Calendar`). Find this show's entry
   and take its detail-page link. Some calendars open details in a slide-over panel
   with no URL of its own (the Fillmore, for one). Then use the ticketing page the
   panel's Buy button points to.
4. The ticketing platform's own event page (Ticketmaster, AXS, Eventim, Opendate,
   Tixr, Eventbrite, InstantSeats, Dice, Etix).
5. Ask Dan, as an explicit question in the confirmation list.
6. Only if he has no link either: `Event URL` falls back to the venue's calendar URL
   (`Venue Event Calendar`), and `Purchase URL` stays `-` (2026-10-27, Dan). A
   calendar URL in `Event URL` is a known placeholder; pre-flight 0c and the
   find-potential-tickets audit keep flagging it until a child page replaces it.

**Never a reseller or an aggregator.** On Buy and Choose rows, neither column takes
StubHub, Vivid Seats, SeatGeek, TicketSmarter or other resale links, nor JamBase,
Songkick, Bandsintown or other listing sites - including their tracking redirects
to a real seller. (A Sell row's `Purchase URL` is Dan's own resale listing and is
the one exception.) When the venue page and a ticket seller disagree, the venue
page wins for `Event URL`.

**Record new patterns.** When a venue's child-page or ticket-link shape is seen for
the first time, add it to that venue's `Event URL Pattern` / `Purchase URL Pattern`
in `venues.tsv` in the same commit.

**Strip session parameters** before writing a URL: drop `CFID`, `CFTOKEN`, `utm_*`,
`fbclid` and similar. Keep the parameters that identify the event (InstantSeats
`fuseaction` and `eventid`, an Eventim `afflky`).

**When none is found** for a current row's `Venue Event URL`, write `-`, not a
generic page. Say so in the log, and let pre-flight 0c pick it up again as the show
gets closer. (Buy and Choose potentials rows use the calendar fallback in step 6
above instead.)

---

## Routine 1 — New Ticket Purchase

**Trigger:** `label:ticket-receipt -label:processed`

**Step 1 — Parse the email**

Extract: artist, supporting act(s), show date/times, venue, seat info, ticket access
method, ticket quantity, face value, fees, total cost, purchase date, order numbers.

**Doors time is a required field, not optional.** If the receipt doesn't state it, look
it up per the **Doors Time Rule** (event page, then venue defaults) before writing the
row or the calendar event. Decide whether the ticket is GA or reserved from the seat
info. That decides the calendar start time in Step 4.

**Venue Event URL is required too.** Take it from the receipt if it links to the
event, otherwise find it per the **Event URL Rule** (venue calendar, then the ticketing
page). In verify-and-enrich mode (Step 1b), replace a `-` or generic URL the modal
carried over.

**Ticket quantity rule (Ticketmaster and similar).** Ticketmaster confirmation
emails state only the order total - no quantity, no per-ticket price (that
breakdown sits behind the "View Details" link). Quantity must never be defaulted
to 1. Derive it when the email allows (a seat range like "Seats 112-113" = 2;
total divided by a known per-ticket price), and otherwise: **if the order total
is at or above `merch.event_cap` in config.yaml, stop and ask Dan to paste the
receipt's order-detail data or confirm the order was a single ticket.** Below the
cap a single ticket is a safe default for this channel; at or above it,
multi-ticket and package orders are common and a wrong quantity corrupts the
Group flag, the budget split, and the per-ticket face value (the 2026-10-16
Allison Russell order was recorded as 1 ticket at $433.50 face; the receipt
showed 3 at $136.00). Record in the log how the quantity was determined whenever
it was not explicit in the email.

**Pasted order-detail block.** A forwarded Ticketmaster receipt may include an
order-detail block pasted from the account receipt page (quantity, per-ticket
price, fees). It can appear ANYWHERE in the message - above the forwarded "You
Got Tickets" body, below it, or between forward headers - so scan the whole
message for it, not just the tail. When present, take quantity, per-ticket
price, and fees directly from the block and skip the `merch.event_cap` prompt:
the block IS the receipt data that prompt would otherwise ask for. Note
`Qty: N (pasted order detail)` in the log.

**Quantity/Group coupling.** Ticket Quantity >= 2 in the private row requires
`Group=Y` on the public row (the ticket-count chip only renders for Group rows);
when writing either field, verify the other agrees.

**Insurance and separately-billed add-ons.** A charge the email says is "billed
separately" (e.g. Allianz Event Ticket Insurance) is NOT inside the platform's
stated total - never derive face value by subtracting it. Total Cost in the
private row includes such add-ons on top of the platform total, itemized in
Private Notes.

**Step 1b — Provenance check: was this purchase already recorded in-page? (#152)**

Using Step 0b data, check `live_shows_current.tsv` for an upcoming row matching the
receipt's artist + show date. If one exists, fetch
`dan2bit/live-shows-private → current_private.tsv` and check the matching row's
Private Notes for the **`in-page purchase YYYY-MM-DD`** marker (appended by the site's
🎟 bought modal).

- **Marker found → verify-and-enrich mode.** The purchase is already recorded; do NOT
  append new rows to either repo. Steps 2–4 still run (the modal never creates
  calendar events). Step 5 becomes enrichment: compare the receipt against both
  existing rows and fill what the modal couldn't know — order numbers, doors/start
  times, exact seat assignment, supporting act — via full-file update commits
  (public → `staging`, private → private `main`, verbatim-key rule still applies).
  Steps 5b/6/7 are verification-only (the modal + reconciler already did the work).
- **No marker / no row → standard mode.** Proceed as written; the CI reconciler still
  owns Steps 5b/6/7's public half once your Step 5 commit promotes to `main`.

**Step 2 — Apply venue defaults**

| Venue | Doors | Show | Notes |
|---|---|---|---|
| The Birchmere | 5:00 PM | 7:30 PM | GA Seated (first come; seating begins 6:30 PM); always free parking |
| Hamilton Live | 6:30 PM | 8:00 PM | Paid parking |
| Rams Head On Stage | 1 hr before show | — | — |
| Wolf Trap Filene Center | — | — | Use ticket for times |

**Seat Info / GA label.** Write the venue's `Default Seat Label` from `venues.tsv` to
`Seat Info / GA` in `current_private.tsv`, not the ticket-type code printed on the
receipt. A blank label means record what the receipt says. A receipt that names a real
seat or table overrides the label only where the venue's `Seating` cell says so (Union
Stage, Jammin' Java, Pearl Street Warehouse); at the Birchmere and the Atlantis,
Ticketmaster prints placeholder row and seat text and the label wins. The label never
changes the Doors Time Rule outcome: no assigned seat still means GA.

"An Evening With" billing means no supporting act. VIP tickets get `(VIP)` appended
to the calendar event title.

**Step 3 — Check autograph books**

Look up headliner and known supporting acts in `autograph_books_eligibility.tsv` (which artists are in the books + page numbers) crossed with `book_signatures.tsv` (which artists have signed) and `hat_signatures.tsv` (hat completion).

- In RHBS and not yet signed → prepend `BRING RHBS — [Artist] p.[N]` to calendar description
- In APS and not yet signed → prepend `BRING APS — [Artist] p.[N]`
- Already signed → no reminder

**Unsigned items to bring:** run `python3 tools/items/ledger.py bring --show YYYY-MM-DD` once
the show row exists (or read `data/items.tsv` against `data/show_goals/item_signatures.tsv`),
show Dan the unsigned items it lists for the bill, and ask what he wants to bring. What he
picks is prepended to the calendar description as `Bring: [item]; [item]`. The list is only a
prompt - see `CALENDAR_WORKFLOWS.md` → Show-Goals Check, Step D.

**Already owned:** run `python3 tools/items/ledger.py owned --show YYYY-MM-DD` and write the
`DO NOT BUY AGAIN: ...` line it prints under the `Bring:` line. No question to ask - see
`CALENDAR_WORKFLOWS.md` → Show-Goals Check, Step E.

**Hat signing eligibility:** per `data/show_goals/hat_eligibility.tsv` (#115) — `Yes` =
target for signing. Already-signed comes from `data/show_goals/hat_signatures.tsv`
(canonical for actual signers). Web search only for artists absent from the eligibility
file — and add the resulting row while you're there.

Venue likelihood for artist interaction (Yes / Maybe / No) per `venues.tsv`; flag for
confirmation if venue not listed.

**Step 4 — Create calendar event — MANDATORY, NOT OPTIONAL**

Per **`CALENDAR_WORKFLOWS.md` → Event Type 1 — Show Events**. **Start time follows the
Doors Time Rule:** a GA ticket starts at doors. A reserved seat may start at show time
only if the description carries the doors time. **Location comes from the venue's `venues.tsv`
Parking cell, not its Address,** unless Parking says on site; run the pre-save Location
check in `CALENDAR_WORKFLOWS.md` → Location before saving, and stop and ask Dan if the
Parking cell is blank or the venue has no row. A purchased show is not
fully processed until it has a corresponding calendar event — the TSV row and the
calendar entry are treated as a single unit of work, not two independently-optional
outputs. This applies regardless of ticket access method (paper, mobile barcode,
Ticketmaster SafeTix, etc.) — no ticket type is exempt. If calendar event creation fails
or is skipped for any reason (tool error, ambiguous venue timing, Dan not yet available
to confirm details), the routine is **not complete** — do not proceed past this step
silently. Surface the failure/blocker to Dan explicitly and hold the routine open (do
not apply `processed`, do not write the log draft as if calendar creation succeeded)
until it is resolved or Dan explicitly defers it.

**Step 5 — Commit to both repos**

Per **`DATA_WRITE_PROTOCOLS.md` → `live_shows_current.tsv` write protocol**:
- Public fields → `data/live_shows_current.tsv` on `staging` in `dan2bit/live-shows`
- Private fields → `dan2bit/live-shows-private → current_private.tsv` on `main`

Two separate commits to two separate repos.

> **Verbatim-key rule (2026-07-16).** The sidecar row's `Show Date` and `Artist` MUST be copied verbatim from the public `live_shows_current.tsv` row just written — never re-derived from the receipt. Three cost-hiding key mismatches came from re-derivation: a wrong diacritic (Popovič for Popović), a short name where the public row carries the full billing ("Taj Mahal" vs "Taj Mahal and the Phantom Blues Band"), and a purchase date recorded in the Show Date column. The client join now normalizes diacritics/case and console-warns orphaned sidecar rows on authed load, but billing-name and date drift still orphan the row until someone reads the console.

**Step 5b — Verify Prev/Next brackets (reconciler-owned since #152)**

Bracket recompute after a purchase belongs to the CI reconciler
(`scripts/reconcile_purchases.py`, run by `potentials-maintenance.yml` on every
`current.tsv` change that reaches `main`). **Do not hand-recompute.** After the Step 5
public commit auto-promotes, confirm the workflow ran and the brackets around the new
show date are correct. If CI is down or the run failed, flag it in the log and to Dan —
a hand-fix is a last resort, noted explicitly, and will be re-verified by the next run.

**Step 6 — Potentials removal: verify public (reconciler), delete private twin (yours)**

- **Public (`live_shows_potential.tsv`):** the reconciler removes any row matching the
  new upcoming row on **exact Artist + first ISO date** and re-sorts. Verify the row is
  gone after promotion. Exact keys only, by design — if the potentials row carried a
  billing variant or a different date string, the reconciler correctly no-ops; remove
  that row manually (fresh SHA, re-sort, `staging`) and note the key mismatch in the log.
- **Private twin:** if `dan2bit/live-shows-private → potential_private.tsv` has a row
  for this artist + date, delete it (private repo `main`). In verify-and-enrich mode
  the modal already deleted it — verify, don't re-delete.

**Step 7 — fast_track: verify public (reconciler), delete caps twin (yours)**

- **Public (`data/fast_track.tsv`):** the reconciler removes the row on exact Artist
  match. Verify after promotion; same manual-fallback rule as Step 6.
- **Private twin:** delete the artist's row from
  `dan2bit/live-shows-private → fast_track_caps.tsv` (private `main`), line-preserving —
  keep the leading `#` comment block intact. In verify-and-enrich mode the modal
  already deleted it — verify only.

**Step 8 — Pre-log calendar validation (MANDATORY, blocking)**

Before writing the activity log draft or applying `processed`, re-query the calendar
(`Google Calendar:list_events`, `redhat.bootlegs@gmail.com`, date-bounded around the
show date) and confirm a timed event exists for this show, with a title matching the
artist, a start time that follows the **Doors Time Rule** (doors for a GA ticket,
doors or show time for a reserved seat), and a **Location that follows
`CALENDAR_WORKFLOWS.md` → Location** (the `venues.tsv` Parking place, or the venue
Address only when Parking says on site). A GA event that starts at show time
while a doors time is known counts as **details mismatched** below, and so does a
Location that is blank, a bare venue name, or the venue's own address at a venue whose
Parking names a separate lot. This is a positive
verification step, not a re-statement of Step 4 — it exists specifically to catch cases
where Step 4 appeared to succeed but the event was never actually created or committed
(tool call silently no-op'd, wrong calendar targeted, wrong date, event created then
lost), and to catch cases where a show's data made it into `live_shows_current.tsv`
through any other path (manual edit, bulk import, other routine) without ever going
through Step 4. This check does not depend on ticket type — paper-ticket and e-ticket
purchases alike have gone missing from the calendar in practice, so both are verified
identically.

- **Event found, details match:** proceed to Step 9.
- **Event found, details mismatched** (wrong time/date/title/location): fix it now — this is
  still Routine 1's job, not a deferred cleanup item. Note the correction in the log.
- **No event found:** treat as a Step 4 failure. Do not proceed to the log draft or
  `processed` label. Create the missing event now, per `CALENDAR_WORKFLOWS.md` → Event
  Type 1, then re-verify.

**This step cannot be skipped even if Step 4 "looked" successful in conversation.**
Tool calls can return a success payload for an event that doesn't end up on the visible
calendar (wrong calendar ID, silent auth issue, etc.) — the only reliable confirmation
is a fresh read-back.

**Step 9 — Activity log draft** (subject: `[LOG] Routine 1 — [Artist] ticket — YYYY-MM-DD`)

Include explicit confirmation in the log body that the calendar event was verified
present (Step 8), not just "created," with its saved Location and the Parking case it
came from.

Include a `Doors:` line for every receipt. Give the time and its source (receipt,
event page, venue default), or say "not published". If not published, say whether the
ticket is GA and when the next pre-flight sweep will re-check it.

Include an `Event URL:` line for every receipt: the URL written and where it came
from, or "not found" and when the next pre-flight sweep will re-check it.

Include a `Qty: N` line for every receipt, noting how the quantity was determined
when the email did not state it (derived from seat range, receipt data pasted by
Dan, single-ticket confirmation). A log with no quantity line is what allowed a
wrong default to pass review unnoticed.

**Final:** Apply `processed` label.

---

## Routine 2 — Post-Show Notes

**Trigger:** `label:show-notes -label:processed`

**Step 1 — Find the matching email and show**

Find the matching calendar event and `live_shows_current.tsv` row.

**Step 2 — Update the calendar event**

Append setlist info only. Never put spending or any dollar amount on the event (No price data rule in
`CALENDAR_WORKFLOWS.md`); spending goes to `spending.tsv` in Step 3. Only for upcoming or same-day
events — never past shows.
Per **`CALENDAR_WORKFLOWS.md` → Updating a show event**.

**Step 3 — Append to `spending.tsv` MANDATORY — DO NOT SKIP**

Per **`DATA_WRITE_PROTOCOLS.md` → `spending.tsv` write protocol**.
Commit to `main` in `dan2bit/live-shows-private`.

**Step 4 — Update autograph records (if applicable)**

If book autograph: append a row to `book_signatures.tsv` — next `seq`, signer, `book`
(`APS` or `RHBS`), attribution, show_date, venue (leave region/photo_ref/legible/confidence
blank). This is the canonical record; per-artist `book_detail` and completion badges are
derived from it by the builder. Attribution vocabulary per `docs/GOALS_SPEC.md` §
Source binding syntax:
- self-signing → `self` or blank
- band member signing → `of <band>` (credits both signer AND band)
- opener / guest / co-bill → `w/ <band>` or `co-bill w/ <band>` (credits signer only)
- alias case (book printed under a different name) → `<n> entry` (credits both)

If the signer is not yet in `autograph_books_eligibility.tsv`, that means the physical
book has an entry for them that's not tracked yet — add a row with `In APS`/`APS Page`/
`In RHBS` populated for the book(s) they appear in. This is a data-integrity backfill,
not a routine step; usually the signer is already in the eligibility file.

If hat autograph:
1. Update `hat_signatures.tsv` — append a row: next `seq`, signer, attribution, show_date, venue (leave region/photo_ref/legible blank). This is the canonical record.
   Pick the attribution per `docs/GOALS_SPEC.md` § Source binding syntax:
   - the headliner or a solo opener signing for themselves → blank
   - a member of a band act (headliner or support band) → `of <band>`
   - a touring/backing player in a solo-named act, or an opener signed at the
     headliner's show → `w/ <act>` (e.g. Laura Chavez `w/ Vanessa Collier`,
     Pops Magalhães `w/ Artur Menezes`)
2. Update `data/show_goals/hat_eligibility.tsv` — if the signer is an `of <band>` member
   or backing singer of a `No`-rated act, flip that act to `Yes` with a membership `Basis`
   (materialized-exception rule, #115). Basis records membership facts only — never
   signature assertions; completion lives in `hat_signatures.tsv` alone. A `w/` signer
   never flips the act: a male bandleader's act stays `No` (see the hat protocol in
   `DATA_WRITE_PROTOCOLS.md`). A signer whose act has no eligibility row gets one.
3. **Support-act signer → `artists.tsv` row.** If the signer is a support act, or a
   member of a support band, and that act has no `artists.tsv` row yet, add it now, on
   its first appearance (exception to the second-appearance rule; see
   `DATA_WRITE_PROTOCOLS.md` → `artists.tsv` counting policy). A touring player in a
   backing band gets no row. The row is part of Step 5's bundled commit, and Step 5b's
   count check covers it.
4. **Red Hat Signers playlists.**
   - Spotify (`16iFg2ws9smr9vGVNaI3FK`): append one track by the signer (or their band)
     at position = `seq`, and confirm the choice with Dan.
   - Bandcamp (#501): if `tools/research/follows/dan2bit-bandcamp-collection.tsv` has a
     digital release by the act, add the signer to the build checklist on #501; if the act
     is on Bandcamp but nothing digital is owned, add it to the purchase list there; if not
     on Bandcamp, add it to the not-accessible list. Dan adds the track in the app.
5. `signers/index.html` rebuilds automatically from `hat_signatures.tsv` via
   `.github/workflows/signers-rebuild.yml` once Step 5's commit promotes. The
   hand-maintained Google Doc this replaced is retired (2026-09-29, #412) — no manual
   append.

**Step 5 — Commit public file changes to `staging` — bundle same-show files, don't sequence them (2026-07-19)**

Per **`DATA_WRITE_PROTOCOLS.md` → `artists.tsv` counting policy**. Files committed:
- `data/live_shows_current.tsv` — status → attended; Setlist, Notes / Memories,
  Artist Interaction filled; also update `dan2bit/live-shows-private → current_private.tsv`
  for actual Food & Bev / Parking / Merch
- `data/artists.tsv` — always included (a new row gets its `Bandcamp URL` per
  **Bandcamp URL upkeep** below)
- `data/show_goals/book_signatures.tsv` — if a book was signed (canonical event log)
- `data/show_goals/autograph_books_eligibility.tsv` — only if backfilling a signer who
  was in the physical book but not yet tracked (rare)
- `data/show_goals/hat_signatures.tsv` — if the hat was signed
- `data/show_goals/hat_eligibility.tsv` — if a membership exception was flipped or a new artist row was added
  (including a support-act hat signer's new row, Step 4 hat item 3)

**Commit `live_shows_current.tsv` and `artists.tsv` together in one `push_files` call**
(plus any of the `show_goals` files above touched this run) — per
`DATA_WRITE_PROTOCOLS.md` → "Multi-file same-show commits." Do **not** commit
`live_shows_current.tsv` and `artists.tsv` as two separate sequential
`create_or_update_file` calls: on 2026-07-19 that sequencing let the `artists.tsv`
Times Seen bump promote to `main` before the `live_shows_current.tsv` status→attended
commit did, and `audit-times-seen.yml` fired in between and falsely flagged two
artists as overcounts against a ledger that hadn't counted the new show yet. The
private-repo commits (`current_private.tsv`, `spending.tsv`) stay separate — the
public/private split is still two repos, two commits, never one — but everything
landing in `dan2bit/live-shows` for this show goes together.

**High-footprint shows — consider a PR branch instead of sequential staging
pushes (2026-09-25).** The rule above bundles everything available in ONE
pass into ONE commit, but it doesn't cover a show whose processing genuinely
spans more than one commit in time - most commonly a brand-new headliner
(first `artists.tsv` row) with real artist interaction (both `hat_signatures.tsv`
and `book_signatures.tsv` touched), followed later in the same session by a
supplemental correction (Dan supplying a verified Spotify URL / YouTube handle
after the fact, once the routine had already committed without one rather than
guess). Each of those is a separate push to `staging`, and each independently
triggers `artist-modal-index.yml` via its `artists.tsv` input - a workflow that
fully regenerates and rewrites the derived index file rather than patching it.
Two such regenerations racing (one still mid-flight when the next commit's own
promote-and-regenerate cycle starts) produces a genuine, unresolvable git
conflict in that file - not a bug in the retry logic, which correctly bails
rather than guessing, but real lost wall-clock time and a failed CI run
needing a human look. Nothing in the source data is ever at risk (the
conflict is confined to a 100% regenerable artifact), but it's still worth
avoiding: if a supplemental correction arrives before you've committed, fold
it into the same bundled commit rather than following up separately. If the
show's own footprint is large enough that more touches are clearly still
coming, do the whole show on its own branch and hand Dan one PR to
squash-merge - that collapses however many commits happen along the way into
exactly one push to `staging`, so the regeneration pipeline only fires once
no matter how the work was paced.

Commit message: `post-show: [Artist] [YYYY-MM-DD]`

**Step 5b — Times Seen reconciliation (MANDATORY, blocking)**

Before writing the activity log draft or applying `processed`, reconcile the ledger
against `artists.tsv`'s manual count columns for **every artist on this show's bill** —
headliner + support + any combined-bill components. Run
`python3 scripts/build_artist_index.py` (the builder is the source of truth for the
count: it recomputes from `history/*.tsv` + `live_shows_current.tsv` attended +
`seen_with.tsv`, deduped by date, with combined-bill components attributed via the
`Via` column). For each bill artist, compare the builder's `seen.count` / `first` /
`recent` against `Times Seen` / `First Seen` / `Most Recent Seen` in `artists.tsv`.
This is a positive verification step, not a re-statement of Step 5 — it exists
specifically to catch the drift class in #119, where Step 5 committed `artists.tsv`
but a recent attended show or a support-slot appearance never got tallied into
`Times Seen` (the same "the count and its reconciliation are a single unit of work"
treatment Step 8 gives the calendar event in Routine 1).

- **All bill artists match:** proceed to Step 6.
- **Mismatch found (undercount):** correct `Times Seen` / `First Seen` /
  `Most Recent Seen` in `artists.tsv` now and re-commit to `staging` — this is still
  Routine 2's job, not a deferred cleanup item. Note the correction in the log.
- **Overcount from a notes-only sighting** (a show that exists only in a prose Notes
  field, not a structured Artist/Support row): the builder correctly can't count it —
  do **not** edit the count down. Flag it in the activity log instead.

**This step cannot be skipped even if Step 5 "looked" successful in conversation.**
When the `--check` audit primitive from #119 (`feat/times-seen-audit`) lands, this step
switches to running that — a fast, exit-non-zero mismatch report — instead of a full
build + manual compare.

**Step 6 — Open a GitHub issue for YouTube playlist creation; update setlists JSON if MULTI**

**The issue body MUST be built from the live template file, never reconstructed from
memory or from a prior issue's body (2026-08-30 correction — see below for why this
is now explicit).** Before drafting the issue:

1. Fetch `.github/ISSUE_TEMPLATE/playlist.md` live via `github:get_file_contents` —
   every time, even if the pipeline "hasn't changed recently." The template is the
   only source of truth for the current Task List; it has changed before (most
   recently 2026-08-15, moving from a manual runbook to the scripted
   `youtube_upload_show.py` / `youtube_create_playlists.py` pipeline) without every
   downstream habit catching up.
2. Fill in every `{{PLACEHOLDER}}` token from data already in hand this routine —
   `{{HEADLINER}}` / `{{SUPPORT}}` from the show's bill, `{{SETLIST_FM_*}}` from the
   setlist.fm link(s) parsed this routine, `{{*_HANDLE}}` per the handle sourcing rule
   below, `{{DATE_ISO}}` from the show date, `{{VENUE}}` short form, `{{SHOW_NOTE}}`
   from the show's public Notes. No placeholder should remain in the posted body.
3. `github:issue_write` has no template-selection parameter — it is not aware of
   `.github/ISSUE_TEMPLATE/` at all, unlike the "New Issue" picker in the GitHub web
   UI. Fetch-then-fill (steps 1–2) is the only way to get a template-correct body
   through this tool; there is no shortcut that lets the tool do it for you.

**Why this is spelled out:** on 2026-08-28, four open `playlist`-labeled issues
(#296, #297, #300, #308) were found to carry either the pre-2026-08-06 manual runbook
or a paraphrased, compressed version of the post-2026-08-15 template — never the
literal file. Nothing in this step previously said to fetch the template, and this
step's own prior wording ("Body includes only the setlist.fm link and the artist's
YouTube channel handle — the two pieces of data actually needed to build the
playlist") was itself stale advice from before the scripted pipeline existed, and
actively encouraged reconstructing a minimal body from memory instead of using the
real template. All four issues were corrected in place; this step is rewritten so the
same drift can't recur silently.

**Single-setlist shows:** Open one issue by default following the fetch-then-fill
procedure above. Title: `Playlist: [Artist] — [YYYY-MM-DD] ([Venue short name])`.
Label: `playlist`. **Handle sourcing rule:** look up each bill artist in
`data/artists.tsv` first and use the `YouTube Channel` value verbatim when present;
only search YouTube when the artist has no row or the column is blank. Tag provenance
next to each handle in the issue body — `(from artists.tsv)` or `(web lookup —
verify)` — so a guessed handle is never mistaken for a curated one. **Do not include
cost/spending data** (parking, food & bev, merch, ticket cost, or any other dollar
figure) in this issue — this is a public repo issue and that data belongs in
`spending.tsv` / `current_private.tsv` only (2026-07-19 correction; earlier issues in
this repo predate the rule and were not retroactively edited). Non-cost show notes
(artist interaction, banter, etc.) belong in the template's Show note section. This
step is opt-out, not opt-in — create the issue unless the show notes email explicitly
states no footage was taken (e.g. "didn't record," "no video this time," "phone
died," "left early, no recording"). The mere absence of a video/YouTube mention in the
notes is NOT grounds to skip it — that absence is the default case, and the default is
to open the issue. If genuinely uncertain whether footage exists, open the issue
anyway and note the uncertainty in the Show note section; a closed-out issue costs
nothing, a missing one loses the reminder entirely.

**MULTI shows (two or more setlist.fm links provided):**

A show with exactly one setlist.fm link is not a MULTI show, even when several acts appeared in that setlist (a sit-in covered by the headliner's setlist, for example): write the URL directly in `Setlist.fm URL`, with no marker and no sidecar entry.

1. Set `Setlist.fm URL` in `live_shows_current.tsv` to `MULTI:YYYY-MM-DD` (the show date). This marker and the sidecar entry in item 3 are one change; never write one without the other.
2. Open **one combined playlist issue** via the same fetch-then-fill procedure —
   title as above; include all setlist.fm links plus each artist's YouTube channel
   handle (support acts first, headliner last), each handle sourced and
   provenance-tagged per the handle sourcing rule above. Same cost-data exclusion and
   opt-out default as above apply.
3. Update `data/setlists/<year>.json` by appending an entry keyed on `YYYY-MM-DD`:

```json
"YYYY-MM-DD": {
  "event": "[Headliner] w/ [Support]",
  "setlists": [
    { "artist": "[Support Act]", "url": "https://www.setlist.fm/setlist/..." },
    { "artist": "[Headliner]", "url": "https://www.setlist.fm/setlist/..." }
  ]
}
```

   Order: support acts first (in bill order), headliner last. Write the marker (item 1) and this entry in the same commit as the other Routine 2 changes, as one multi-file commit to `staging`, fetching a fresh SHA for each file first. A marker with no entry leaves the show's setlist button empty on the site. If Dan says "make only one playlist issue for the combined show," that is this step.

**Step 6b — Open ONE `Photos:` issue for the show (when any photo was taken)**

One issue per show, not per artist. Open it whenever the notes mention any photo at all - with an artist, a pre-show selfie, a crowd shot, a stage portrait, or memorabilia (a setlist, a pick, the hat after a signing, anything signed). Fetch `.github/ISSUE_TEMPLATE/photo.md` live and fill every `{{PLACEHOLDER}}`: title `Photos: [Headliner] — [YYYY-MM-DD] ([Venue short name]) — before [NEXT_SHOW_DATE]`, label `photo`, the bill line, and the expected-photos checklist built from the notes - one `with-artist:` line per person named (sidemen included, in the library's spelling; a billing variant resolves through `recommend_aliases.tsv`, so add a row there rather than guessing), a `pre-show selfie` line if one was taken, a `memorabilia:` line per item. Delete the checklist lines that do not apply. `{{NEXT_SHOW_DATE}}` (title and body) is the date of the earliest `upcoming` row in `live_shows_current.tsv` after this show - purchased shows only, the same rule as the Prev/Next brackets; with nothing upcoming, write `the next show`. It is the filing deadline: the Immich app uploads the on-device original, and the Google Photos free-up that usually precedes the next show purges it, after which the photos must be re-downloaded before they can be filed. The template carries that reminder and the close-out contract; do not paraphrase either.

In short: Dan uploads each photo from the phone into the Immich album that says what it is (that album is the photo's kind), creates a per-photo share link, and posts it as a comment, link first, one comment per photo - `artist="..."` when the person is not the headliner or the photo is a stage portrait, `subtype=... [signed] [artist="..."]` for memorabilia, `close` on the last one. `close-photo-issue.yml` files each photo and replies with the links; the issue stays open until `close`, which also holds the show row back from rollover until the photos are in.

Memorabilia photographed at the show is filed through the same issue, but the *item* goes into the items ledger (`data/items.tsv`, with one row per signature in `data/show_goals/item_signatures.tsv`) via the `item-log` skill - the photo pipeline records the picture, the ledger records the thing. Record the item first, then the photo comment can carry `item=N` and the link is stored on the item. Do **not** touch `artists.tsv` — it carries no photo column.

**An unsigned CD or LP is photographed once it is signed, not before.** Bought unsigned at a show, it goes into the ledger with no photo, it is not listed among the photos the show's photo issue expects, and `ledger.py needs-photo` leaves it out. Unsigned picks, setlists and posters are one of a kind and are still photographed. When the show notes say something already in the ledger came back signed, that is a signature on the existing item (`ledger.py sign`), and the photo is owed from then.

**The items ledger is hand-kept and item numbers are permanent.** New items are appended with the next number; never renumber, reorder or reuse one. The purchase bonus on the artist graph and the map reads these two files directly. `python3 tools/items/ledger.py check` validates them (the data-hygiene run applies it), and `ledger.py add`, `sign`, `set-photo` and `import-bandcamp` are the scripted ways to write them. Names only: no prices, order numbers or account details.

**Step 7 — Activity log draft** (subject: `[LOG] Routine 2 — [Artist] post-show — YYYY-MM-DD`)

Include explicit confirmation in the log body that the Step 6 playlist issue (and Step
6b photos issue, if any) was built from a live fetch of its `.github/ISSUE_TEMPLATE/`
file (`playlist.md` / `photo.md`), not reconstructed from memory.

Also confirm the setlist step in the log body: for a MULTI show, that the `MULTI:` marker and its `data/setlists/<year>.json` entry (name the date key) were written in the same commit; for a show with a single setlist.fm link, that the URL was written directly with no marker.

**Final:** Apply `processed` label.

---

## Routine 3 — Pre-Sale / On-Sale Alert

**Trigger:** `label:ticket-alert -label:processed`

**Step 1 — Parse the email**

Classify each artist mention:

**Case A — Tickets already on sale:** Filter to Strong/Medium tier artists, apply the
calendar conflict rule, present tiered recommendations with ticket links.

**Case B — Specific future on-sale time given:** Strong tier only, confirmed open date,
apply the calendar conflict rule before creating an on-sale reminder (Step 4).

**Calendar conflict rule (mandatory before any recommendation or potentials write):**

- **Timed show already booked:** skip silently.
- **All-day `NO SHOWS` block:**
  - Strong tier → add Pass row with `Watching For` = `block`
  - Medium or lower → skip silently.
- **Date open:** proceed.

**Conflict wording in public files (hard rule):** a Pass row for a calendar block records
the generic conflict only - the `block` reason tag. Never write a block's dates or its
reason (travel, a family event, rest) into any public column. The same holds for every
other public note: say "falls in a calendar block" or "clear", and never describe a
neighbouring block. Block dates and reasons live on the calendar only; they say when the
house is empty. A direct conflict with another show may name that show - it is already
public on the Current tab.

**Seat wording in public files:** seat, table, section and tier details are private for
**upcoming** shows only. Once a show is attended, where Dan sat is a memory and may be
explicit (the `Vantage:` field, a row or table).

**Check before every public commit:** run `python3 scripts/check_public_notes.py --strict`
before committing any public TSV in Routines 1-6, the same way `validate_current.py` and
`validate_potential.py` are run. It scans the notes columns of the current, history,
potentials and research files for order references, calendar-block details, ticket counts,
purchase-channel details, dollar amounts and (upcoming rows only) seat locations. A finding
means the detail belongs in the private sidecar; a deliberate exception is recorded in
`data/public_notes_allow.tsv`, never by loosening the rule. `auto-promote.yml` runs the same
check and will not promote a commit that fails it.

**Songkick note:** If a show surfaces first or exclusively on Songkick (not yet on BIT,
Seated, or venue site), flag the source provenance in the recommendation summary.
Do not suppress — just note it.

**IMP newsletter:** Flag any Atlantis show featuring a local DC artist as a gift card
opportunity.

**New venue first-contact note:** A venue's first-ever email typically arrives
unlabeled (and may land outside Primary) — Dan only adds the Gmail filter that applies
`ticket-alert` automatically after confirming receipt of that first email. So if a
known/expected venue is suspected of having emailed but nothing surfaces under
`label:ticket-alert -label:processed`, check unlabeled inbox mail from that sender
before concluding there's nothing new — the absence of the label doesn't mean the
absence of the email.

**Blues Alley direct-subscription newsletter — superseded for discovery (2026-09-19).**
The venue's own HTML newsletter subscription sends unparseable image-based mail (no
extractable text). This is no longer worth troubleshooting or reporting the parse
failure on — `watch-alert` (Routine 9) now covers Blues Alley's InstantSeats listing
directly, headless, with taste-profile scoring the newsletter never had. If this
newsletter surfaces in a Routine 3 sweep and can't be parsed, skip it silently; no
signal is lost.

**Step 2 — Cross-reference current shows and potentials**

Using Step 0b data, for every artist/show surfaced:

1. **In `live_shows_current.tsv` (upcoming):** skip silently.
2. **In `live_shows_potential.tsv`:**
   - Pass → skip silently
   - Buy → remind Dan to complete the purchase
   - Choose → surface as normal recommendation
   - Not present → check `fast_track.tsv` first (per `DATA_WRITE_PROTOCOLS.md → fast_track.tsv protocol`)

**Confirmation required before any potentials write.** Present the full proposed set
(new rows, updates, date-pruning removals) and wait for explicit confirmation.

**Links on every proposed Buy/Choose row - a gate, not a nicety (Event URL Rule,
tightened 2026-10-27).** The `Purchase URL` comes first: it is what Dan clicks to buy.
`Event URL` is required too; it carries into the current row if the show is bought
in-page. Before proposing a Buy or Choose row, work the full **Where to find it**
order above, starting from the venue's `venues.tsv` URL patterns. The confirmation
list shows, for every Buy/Choose row, both URLs and where each came from. Any link
still missing is a numbered question to Dan in that list, not a silent `-`. Write
the fallbacks (calendar `Event URL`, `-` `Purchase URL`) only after he has had the
chance to answer. A Pass row needs neither link.

**Tag every Pass row with its reason.** On a Pass row `Watching For` holds reason tags
(`block`, `distance`, `density`, `repeat`) or `-`, never prose - see
`DATA_WRITE_PROTOCOLS.md` → Pass reason tags. Show the proposed tags in the confirmation
list alongside the row.

**Write the reason, not the status (#440).** When the confirmed row is written, its
`Notes` and `Availability Notes` carry why - fit, bill, source, and any collision named
by artist, venue and date - and never the decision itself or Dan's say-so (`Choose per
Dan`, `upgraded to`, `see Pass entry`, `already purchased`). The `Decision` column is
the status; prose that copies it goes stale the first time the row is changed on the
web. `DATA_WRITE_PROTOCOLS.md` → potentials write protocol has the full convention;
`check_potential_status_notes.py` reports drift after the fact.

**Date pruning:** Identify past-dated rows in `live_shows_potential.tsv` using the Step
0a date. Include in the confirmation step. After removing a past-dated row, check
`artists.tsv`, `follows_master.tsv`, and `new_artist_research.tsv` — if absent from
all three, add to `new_artist_research.tsv`.

**Pass-prune / NAR triage:** Never create an NAR row for an artist already in
`artists.tsv` or `follows_master.tsv`. For festival/multi-artist events, triage the
actual setlist.fm bill (not the marketing slug) and add only untracked artists as
individual rows.

**Hat eligibility upkeep:** any step that adds a new artist row to `artists.tsv`,
`fast_track.tsv`, or `follows_master.tsv`, or a new show row (headliner or named
support) to `live_shows_current.tsv`, also adds a `data/show_goals/hat_eligibility.tsv`
row for any artist not already present (`Yes`/`No` per the #115 semantics; ask Dan when
uncertain).

**Bandcamp URL upkeep:** any step that adds a new `artists.tsv` row also fills its
`Bandcamp URL` cell, using the *Bandcamp artist lookup* in
`tools/research/web-src/scraping_tasks.md` (Claude in Chrome; Bandcamp blocks CI
runners). Reuse NAR's `Bandcamp` value when the artist had a NAR row, but still
validate it. One validated candidate: write it. More than one: ask Dan to pick, with
each candidate's link, location, release count and newest release. Possibly a
different act: ask, and leave the cell blank. None: write `-`. If no Chrome session
is available during the routine, leave the cell blank (= not checked) and say so in
the log draft; the monthly sweep picks up blanks.

**Validate before committing.** Any write to `live_shows_potential.tsv` runs
`python3 scripts/validate_potential.py` first — column count, `Decision` vocabulary,
date and weekday agreement, bracket-column format, and sort order. Write every column
even when empty; an omitted empty field shifts the rest of the row and still passes a
field count. See `DATA_WRITE_PROTOCOLS.md` → `live_shows_potential.tsv` write protocol.

**Step 3 — Autograph book check**

For any show recommendation, per Routine 1 Step 3 logic.

**Step 4 — Create on-sale reminder event (Case B only)**

Per **`CALENDAR_WORKFLOWS.md` → Event Type 3**. Title `ON SALE: [Artist]`; start
exactly 5 minutes before on-sale time; description carries a deep-link purchase URL
plus pre-sale code if present; reminders 24 h + 5 min.

**Step 5 — Activity log draft** (subject: `[LOG] Routine 3 — [source(s)] — YYYY-MM-DD`)

**Final:** Apply `processed` label.

---

## Routine 4 — Artist Newsletter

**Trigger:** `label:artist-mail -label:processed`

Also check `in:promotions -label:processed` for unlabeled newsletters that bypassed the
filter — flag for Dan to move and label manually.

**Subscribed artists:** Canonical source is `Direct Mail` column in
`tools/research/follows/follows_master.tsv`.

**Step 1 — Read the emails and cross-reference**

Using Step 0b data, for any DC/MD/VA show date mentioned:

1. **In `live_shows_current.tsv` (upcoming):** skip silently.
2. **In `live_shows_potential.tsv`:**
   - Pass → skip silently
   - Buy → remind Dan to complete the purchase
   - Choose → surface as pending decision reminder
   - Not present → proceed to Step 2

**Step 2 — Classify and act**

Apply the **calendar conflict rule** before any recommendation or potentials write (same
as Routine 3 Step 1). Then:

- Tour announcements / new shows → buy recommendation or on-sale calendar event
- Pre-sale codes → on-sale calendar event with code in description
- New music releases → surface in conversation; no file action

**Step 2b — `[releases]` weekly digest (`label:releases-digest -label:processed`)**

Produced by `refresh-releases.yml`, sender `alerts@redhat-bootlegs.net`, subject
prefixed `[releases]` with the new-release count. Plain text in the mail body — no
fetching, no parsing. Each entry is `Artist - single/album/etc - "Title"`, a date
range, a Spotify link, and a `tier:` line (an already-tracked artist's follow tier, or
`untracked - no DMV date on file` for an artist not in `follows_master.tsv`).

Handle each entry per the Step 2 rule directly above (surface in conversation; no file
action) — this digest is just a batched, scheduled source for that same rule, not a
different rule. The one thing worth checking before treating an entry as pure FYI: if
the artist is untracked and the release digest is the first time they've surfaced,
that is itself research-queue material — check `artists.tsv`, `follows_master.tsv`,
and `new_artist_research.tsv` per the Routine 3 NAR-triage logic, and propose adding
them to `new_artist_research.tsv` if absent from all three. A release with a DMV date
already on file is a tour announcement, not a release, and gets Step 2's "new shows"
branch instead.

**First-run note (2026-09-19):** this is a first-ever digest category — the Gmail
filter had not been created yet, so mail could arrive unlabeled and sit invisible to
every routine's search. If a `[releases]`-subject thread turns up unlabeled in a
general inbox sweep, apply `releases-digest` by hand and proceed as above; that gap
is now closed by the standing filter (see `EMAIL_SETUP.md`).

**Step 3 — Autograph book check**

Per Routine 1 Step 3 logic for any DC/MD/VA show recommendation.

**Step 4 — Activity log draft** (subject: `[LOG] Routine 4 — [Artist(s)] newsletter — YYYY-MM-DD`)

**Final:** Apply `processed` label.

---

## Routine 5 — Artist Follow / Signup

**Trigger:** `label:artist-follow -label:processed`

**Reminder suppression rule:** If the show is already in `live_shows_current.tsv` or
`live_shows_potential.tsv`, skip entirely. Apply `processed` directly. No log draft.

**Step 1 — Read the emails**

Apply reminder suppression before proceeding.

**BIT "Just Announced" emails require full HTML body parsing.** The plain-text snippet
is truncated; the full HTML body contains the show date, venue, and purchase link
(encoded as `=3D` in quoted-printable; decode before using). The buy link is masked for
tracking but resolves correctly. Always surface date, venue, and purchase link in
conversation before any potentials write.

**Step 2 — Check `follows_master.tsv`**

- Artist not present → propose a new row for confirmation
- Service not marked → note the discrepancy
- Direct Mail not Y for a signup → set to Y and commit to `staging`

**Step 3 — Recommend follow coverage**

Surface gaps. Confirm before adding to services.

**Step 4 — Process any show content**

Apply the **calendar conflict rule** (Routine 3 Step 1). Check `fast_track.tsv` first
(per `DATA_WRITE_PROTOCOLS.md`), then handle per Routine 4 Step 2.

If this creates a `live_shows_potential.tsv` row, run
`python3 scripts/validate_potential.py` before committing. This routine is the suspected
source of the column shift repaired in #314 — several affected rows carry provenance
text reading "Surfaced via Bandsintown / Songkick artist-follow alert", and one was
written as recently as 2026-09. Write all 19 columns explicitly, including the empty
ones — and "empty" means `-`, not a truly blank cell. Two rows added by this routine
2026-09-16 (Kenny Wayne Shepherd, The James Hunter Six) left Ticket Service / Purchase
URL / Event URL as three genuinely-empty cells instead of `-`; see
`DATA_WRITE_PROTOCOLS.md` → `live_shows_potential.tsv` write protocol for the `-` vs
`TBD` distinction and the full incident writeup.

**Step 5 — Activity log draft** (subject: `[LOG] Routine 5 — [Artist] [source] — YYYY-MM-DD`)

No log draft for pure reminders.

**Final:** Apply `processed` label.

---

## Routine 6 — Ticket Sold (Resale)

**Trigger:** `label:ticket-sold -label:processed`

Filter condition: forwards from `dan2bit@gmail.com` with `sold` in the subject. Covers
AXS resales (Rams Head), StubHub, and Ticketmaster resales.

This is the rarest routine — it fires only when a ticket previously purchased and
tracked has been resold. That ticket normally left `live_shows_current.tsv` when it was
*listed* (`DATA_WRITE_PROTOCOLS.md` → Listing a ticket for sale), so by the time this
routine runs its public footprint is a `Sell` row in `live_shows_potential.tsv`.

**Step 1 — Parse the sale notification**

Extract: artist, show date, venue, sale price, platform, net proceeds (after fees).

**Step 2 — Clear the public rows**

Remove the show's `Sell` row from `live_shows_potential.tsv` (partial resale: lower its
`Watching For` ticket count instead). Commit to `staging`.

If a matching `upcoming` row is still in `live_shows_current.tsv`, the listing step was
missed: remove that row too (or update Status if a partial resale) and note the miss in
the activity log.

**Step 3 — Update `dan2bit/live-shows-private → current_private.tsv`**

Remove or update the matching row (keyed `Show Date` + `Artist`). Commit to `main` in
the private repo.

**Step 4 — Append to `spending.tsv`**

Per **`DATA_WRITE_PROTOCOLS.md` → `spending.tsv` write protocol**. Record the sale as
a negative cost row (net proceeds as a negative Ticket Cost) so the ledger reflects the
offset. Commit to `main` in `dan2bit/live-shows-private`.

**Step 5 — Remove from calendar**

Delete the show event from the Dan Concert Calendar if the resale is complete (no
remaining tickets).

**Step 6 — Activity log draft** (subject: `[LOG] Routine 6 — [Artist] [platform] sale — YYYY-MM-DD`)

**Final:** Apply `processed` label.

---

## Routine 7 — Weekly HFTB Diff

**Trigger:** `label:hftb-diff -label:processed`

Sender `alerts@redhat-bootlegs.net`, subject prefixed `[hftb]` with the untracked
count. Produced by `weekly-hftb-diff.yml` on a Friday-morning schedule — the body is
`websrc_diff.py` output, already rendered.

**The triage rules are NOT restated here.** They live in
`ANALYSIS_WORKFLOWS.md` → Workflow 1-W step 4, which is the same triage as
Workflow 1-A steps 2-3: check every newly-surfaced name against all six tracking
files, surface anything unmatched for a tier decision. Duplicating them here is how
the two documents drift, and the rules are the part most likely to change.

What this routine adds over reading the mail is the write-up and the labelling:

**Step 1 — Read the report.** It is plain text in the mail body. No fetching, no
parsing — the scrape and the diff already ran in CI, and the refreshed scrape is
already committed to `staging`.

**Step 2 — Triage** per Workflow 1-W step 4.

**Step 3 — Act on the outcome.** A name worth following becomes a `follows_master`
row (or a NAR row if it needs research first) per `FOLLOWS_PIPELINE.md`. A show worth
attending becomes a potentials row via the Routine 3 rules, calendar check included —
a weekly diff is not an exemption from the clear-date requirement.

**Step 4 — Activity log draft** (subject: `[LOG] Routine 7 — HFTB weekly — YYYY-MM-DD`).
Note the counts and what was promoted, so the next run can tell a quiet week from an
ignored one.

**Final:** Apply `processed` label.

**Nothing to do on a quiet week** — the workflow sends no mail when the untracked and
tracked-new counts are both zero, so an empty label is the normal state between
announcements rather than a sign the job failed. Check the Actions run history if the
silence looks wrong.

**The first mail after a re-baseline is not a normal week.** A `region=3` scrape
diffed against a `region=1` predecessor reports every newly-covered act as new. The
workflow skips the mail on a `rebaseline=true` dispatch, but the *following* week's
diff still carries the tail shift.

---

## Routine 8 — Show Reminders

**Trigger:** `label:show-reminders -label:processed`

Sender `alerts@redhat-bootlegs.net`, subject prefixed `[potentials]` with whatever
is most time-sensitive that week. Produced by `weekly-potentials-digest.yml` on a
Monday-morning schedule.

The label is named for the class, not the sender: anything that reminds Dan to act
on a show he has not yet bought belongs here. The weekly potentials digest is the
first such mail; a later reminder of the same kind can share the label rather than
growing a ninth routine.

**What the digest already checked**, so the routine does not repeat it: on-sale
dates inside 7 days, on-sale dates that have passed with the row still Buy or
Choose, Buy rows whose show is inside 30 days with no purchase recorded, Choose
rows inside 14 days, and Buy/Choose rows missing price or links.

**What it deliberately did NOT check, and this routine must:**

- **Calendar conflicts.** `weekly-potentials-digest.yml` holds no calendar
  credential by design. Before acting on anything in the digest, apply the Routine
  3 rule - check the Dan Concert Calendar for the surrounding window, per artist,
  for hard conflicts, consecutive-night density and personal blocks.
- **Whether a Choose should become a Pass.** The digest reports a Choose sitting
  inside 14 days; it does not judge it. That judgement is the point of the routine.

### Steps

**Step 1 — Read the report.** Plain text in the mail body, already rendered.

**Step 2 — Act per section.**
- *On-sale this week* - calendar check, then buy or set a reminder.
- *On-sale passed, still open* - the on-sale came and went. Either the row is now
  a Pass, or it was bought and the row was never cleared, in which case
  `reconcile_purchases.py` should have caught it and the mismatch is worth a look.
- *Buy with no purchase recorded* - the one that costs money. Buy it, or admit it
  is a Pass.
- *Choose inside 14 days* - decide.
- *Missing price or link* - the `find-potential-tickets` skill fills these.

**Step 3 — Write any decisions** to `data/live_shows_potential.tsv` on `staging`,
with explicit confirmation, per the usual potentials rules. The digest itself is
read-only and changed nothing.

**Step 4 — Activity log draft** (subject: `[LOG] Routine 8 — show reminders — YYYY-MM-DD`).

**Final:** Apply `processed` label.

**Nothing to do on a quiet week** - the workflow sends no mail when every section
is empty, so an empty label is the normal state rather than a sign the job failed.
Check the Actions run history if the silence looks wrong.

**A `Watching For, not read as a date` section is a data note, not a task.** It
lists rows whose free text the parser could not read. That is expected for prose
entries; a high count is the argument for making `Watching For` a machine-readable
column rather than for rewording individual rows.

---

## Routine 9 — Page Watch Alert

**Trigger:** `label:watch-alert -label:processed`

Replaces the retired changedetection.io pod. `[watch] <name>` mail, one per site
with a real change, produced by `.github/workflows/daily-page-watch.yml` (daily
cron; each `tools/watch/watches.tsv` row's own `check_every_days` decides whether
it's actually checked that day). Full design and the `tools/watch/` engine are
covered by the `watch-manager` skill and its own doc pointers — this routine is
just the inbox side: read the mail, decide, log, label.

Unlike Routines 7/8 (one digest, many items), each Routine 9 thread is already
about one site and, for a `venue`-kind site, already pre-filtered to items that
scored taste-profile relevant — `score_candidates.py` (the same engine HFTB uses)
ran before the mail was sent, not after. That means a thread reaching this
routine has already cleared a real bar; treat it as presumptively worth a look,
not as raw material to re-filter.

**Step 1 — Read the mail.** Each line is tagged `[RELEVANT]` or `[filtered]` with
its reason (`tracked: <name> [<files>]`, `off-profile marker`, or `score: <bucket>`)
— for a `venue`-kind site, `[filtered]` lines are shown too, for context, but only
`[RELEVANT]` lines drove the decision to mail at all. An `artist`-kind site's mail
has no tags; the whole page is the subject, so every line is relevant by
construction.

**Step 2 — Act per relevant line.**
- **A new/changed booking at a tracked artist** (`tracked: ...`) — this is
  usually a date the calendar/potentials pipeline should already know about
  from another channel (Routine 3/4/5); cross-check `live_shows_current.tsv`
  and `live_shows_potential.tsv` before treating it as new information. If it
  genuinely is new, handle it exactly like a Routine 3 recommendation — calendar
  conflict check, confirm, write.
- **A booking that scored relevant via genre/taste-graph** (`score: Strong fit`
  or `score: Possible`) — this is real discovery, the kind of signal the old
  raw-diff system had no way to surface. Evaluate per the Routine 3 NAR-triage
  logic: check all six tracking files, and if genuinely untracked, propose a
  `new_artist_research.tsv` row (or a potentials row directly, if the show date
  and calendar clear it and Dan wants to move straight to a decision).
- **An `artist`-kind site's mail** — read the diff at face value; it's a change
  on a page Dan chose to watch specifically because any change on it matters
  (a "No shows announced" placeholder turning into a real date is the classic
  case). Handle per Routine 3/4's new-show logic.

**Step 3 — Activity log draft** (subject: `[LOG] Routine 9 — [site name] — YYYY-MM-DD`).

**Final:** Apply `processed` label.

**Nothing to do on a quiet day** — most days, most sites are either not due (per
their own cadence) or due-and-unchanged; both produce no mail at all, which is
the correct, silent default, same reasoning as every other digest in this repo.
An empty `watch-alert` label most days is not a sign anything failed.

**Adding, retiring, or force-checking a watch is not this routine's job** — that
conversational work belongs to the `watch-manager` skill, triggered separately
("watch this artist's tour page", "retire the X watch", "check Blues Alley now").
This routine only processes mail the system already sent.

---

## Notes

**Inbox monitoring is not automatic.** Trigger routines by saying "there's a ticket
email", "process the inbox", "run Routine 3", etc.

**`data/show_goals/hat_signatures.tsv` is the authority for hat signers**, and
`signers/index.html` (built by `tools/signers/render_signers.py`) rebuilds from it
automatically via `.github/workflows/signers-rebuild.yml` — nothing to hand-maintain.
The Google Doc this replaced is retired (2026-09-29, #412); the about-modal link and
the `signers.` redirect still point to it until that cutover lands separately.

**Google Calendar MCP fails on Android.** Switch to macOS desktop before retrying
calendar operations.

**Songkick ownership:** Songkick was acquired by Suno (AI music generation) in November
2025 as part of a WMG copyright settlement. All Songkick user data transferred to Suno
in April 2026. New artists are followed on BIT and Seated only. See
`tools/research/follows/follows_master.tsv` for current coverage per service.

**YouTube pipeline is separate.** Tracked via GitHub issues (`playlist` label).
Scripts run manually after videos are uploaded to YouTube Studio. **`issue_write` has
no template-selection parameter — it cannot read `.github/ISSUE_TEMPLATE/` the way the
GitHub web UI's "New Issue" picker does.** Any workflow that creates a `playlist`- or
`photo`-labeled issue must fetch the relevant template file live and fill it in by
hand (see Routine 2 Step 6 / Step 6b) — there is no tool-level shortcut.

---

## Routine 10 — Bandcamp Mail

**Trigger:** `label:bandcamp -label:processed`

Also sweep `from:bandcamp.com -label:bandcamp -label:processed` for mail the forward
chain delivered without the label, and apply `bandcamp` (`Label_2`) before handling it.
The chain cannot be tested on demand: a hand-forwarded copy arrives from dan2bit, not
bandcamp.com, so it never matches the redhat.bootlegs filter. Only mail forwarded by
the dan2bit filter keeps Bandcamp as the sender.

Bandcamp mail belongs to the **dan2bit** fan account (https://bandcamp.com/dan2bit),
which holds the purchases, follows and playlists. A Gmail filter on dan2bit forwards
`from:bandcamp.com` to redhat.bootlegs (new mail only, set up 2026-11-07). A filter
here applies `bandcamp`. There is no second Bandcamp account: the dan2bit follow list
feeds nothing personalised that we scrape, so its off-profile follows are just mail
volume (see #496).

The dan2bit account follows off-profile acts too (family, friends, DC punk), so not
every mail is about a tracked artist. Check before acting.

**Step 1 — Classify each mail.** Formats confirmed 2026-12-05 against the first real
batch (16 threads). Every mail comes from `noreply@bandcamp.com`, addressed to dan2bit.
The subject line says which kind it is:
- **New release / pre-order** from a followed artist or label (subjects `New release
  from <artist or label>`, `New releases from <label>` for a digest of several, `New
  from <artist>: <item>` for merch and limited pressings, and `New from <label>, who
  brought you <purchase>` when the label mails you because of something you bought):
  handle per Routine 4 Step 2's "new music releases" rule (surface in conversation; no
  file action). An untracked artist on a release is research-queue material only if
  they fit the taste profile. A label's release from an artist on no ledger is a NAR
  candidate per the Routine 3 NAR-triage logic. Label digests are mostly off-profile;
  check names against the ledgers before proposing anything.
- **Daniel Donato's Cosmic Country live releases** (subject `New release from Daniel
  Donato's Cosmic Country`, one mail per show, often three or more in a row on a run;
  titles read `<City, State> (YYYY-MM-DD)`, the same pattern as the owned items 162 and
  200). The band puts most of its live shows on Bandcamp, and Dan only buys the shows he
  attended, so by default these need no action: log one line and move on. The check that
  matters is the reverse one. For each release date, look for an attended Donato row in
  `live_shows_current.tsv` or `data/history/` on that date (two-night runs count each
  night). If Dan attended and the items ledger has no `bandcamp:album` item for that
  release, he may be missing a purchase: say so in the report and help locate it. Run
  `python3 tools/items/ledger.py import-bandcamp --dry-run` first, since a purchase may
  already be in the collection but not yet imported, then give him the release page link
  from the mail. Never buy anything. A release for a show Dan did not attend is ignored.
- **Artist message / mailing-list mail** (subject `New message from <artist>`; the
  artist's text is quoted in the body, and the same message often arrives twice in
  one thread a few seconds apart, so read it once): treat it like Routine 4 artist
  mail. Tour dates, presale codes and DMV shows go through the same checks (calendar
  conflict, confirm, write). Most are Bandcamp Friday sale codes and merch. Note which
  artists send these (first batch: Allison Russell, Valerie June, Mikaela Davis,
  Sparkbird). If a follow turns out to carry the artist's mailing list, that is
  evidence for a `Direct Mail` equivalence, which #496 has not yet decided. Do not set
  `Direct Mail` from it.
- **Purchase receipts** for dan2bit purchases (subject `Thank you!`, body `Thanks for
  purchasing from <label>`): a receipt means the collection has changed, so bring the
  items ledger up to date in the same pass. First run
  `python3 tools/items/ledger.py import-bandcamp --dry-run` against a fresh pull of
  `staging`; if it reports `0 new Bandcamp item(s)` and the receipt's item `Key` is
  already in the ledger, an earlier export caught the purchase and no re-export is
  needed (2026-12-05: a Dec 3 receipt was already item 287). Otherwise run the
  collection + wishlist export and then
  `python3 tools/items/ledger.py import-bandcamp`, both per
  `tools/research/web-src/scraping_tasks.md` -> *Bandcamp collection + wishlist export*,
  and commit the two changed files to `staging`. Once per routine run is enough however
  many receipts are waiting; purchases usually arrive one album or track at a time.
  Name the new items in the log draft. Nothing from the receipt itself is written:
  never copy prices or order details into the public repo. A purchase that was a gift
  is marked `given-away` in the ledger when Dan says so.
- **Download links, shipping notices** with no receipt in the same run: no file action.
  Merch bought at or for a show goes through the `item-log` skill only if Dan says so.
- **Fan-activity mail** (`<fan> bought new music on Bandcamp`, from another Bandcamp
  fan the account follows): no action.
- **Bandcamp-wide mail** (Bandcamp Daily, Bandcamp Friday, recommendations): no action.
  Bandcamp Friday dates are worth one line in the log draft. The 2027 Bandcamp Fridays
  (announced 2026-12-02) are Feb 5, Mar 5, May 7, Aug 6, Sep 3, Oct 1, Nov 5 and Dec 3.
  Never copy a receipt's card digits, payment id, price or download link into a log
  draft or any file.

**Step 2 — Activity log draft** (subject: `[LOG] Routine 10 — Bandcamp — YYYY-MM-DD`).

**Final:** Apply `processed` label.
