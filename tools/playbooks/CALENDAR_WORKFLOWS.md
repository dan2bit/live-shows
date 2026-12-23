## Calendar Workflows — Live Show Archive

All Google Calendar management for the live-shows project. The email routines in
`EMAIL_WORKFLOWS.md` decide **when** an event is created or updated; this file is the
authority on **how** each event is built.

There are exactly three event types on the Dan Concert Calendar:

1. **Show events** — one timed event per confirmed/purchased show.
2. **NO SHOWS blocks** — all-day or multi-day blocks marking dates when no tickets should be bought.
3. **Ticket purchase (on-sale) events** — timed reminders that fire just before tickets go on sale.

---

## Common Rules (all event types)

- **Calendar:** always `redhat.bootlegs@gmail.com` ("Dan Concert Calendar"). Never use `primary`.
- **Time first.** The `time:get_current_time` MCP tool is no longer supported — do not call it.
  Establish today's date via the **`current-date` skill**
  (`/mnt/skills/user/current-date/SKILL.md`) before any date-relative calendar action —
  availability checks, on-sale timing, "days until" math. The skill reads a real clock
  (shell/Python/JS, in that preference order) and falls back to asking Dan directly if no
  clock is reachable in the session; either way, that result is the sole authority on the
  current date — never the model's internal knowledge or a date implied by conversation context.
- **Search fallback.** If a calendar `q` search returns nothing, fall back to a date-bounded listing.
- **Never edit past events.** Calendar edits apply only to upcoming or same-day events. Past
  events are read-only.
- **Show-goals check is a hard pre-condition for show events — see the dedicated section below.**
  No show event without it, with one standing exception: **venues whose `venues.tsv` `Artist
  Interaction Likelihood` column reads `No` are categorically excluded from the check.** A `No`
  rating means the venue's structure (box/pavilion seating, no backstage access, etc.) makes
  artist interaction essentially impossible there — do not run the eligibility/signature check,
  do not add a goals line, and do not write "no extra show goals" either. Just omit the section
  entirely for that venue's events. This is a **data lookup, not a named-venue exception** — see
  the dedicated section below for the full `Maybe`/`Yes`/`Unknown` handling (#156).
- **Prev/Next Show belongs in `live_shows_potential.tsv` only** — never in calendar event
  descriptions.
- **Confirm before creating a calendar event for an unpurchased show.**
- **No dollar amounts in any event description** (show, NO SHOWS or on-sale). Cost belongs in the
  private repo, never on the calendar. The order or confirmation number stays. See **No price
  data** under Event Type 1.
- **Google Calendar MCP fails silently on the Android app.** Run calendar operations from a
  macOS desktop browser session. If an operation fails, ask Dan to switch to desktop and retry.

---

## Calendar Availability / Conflict Definition

**A date is unavailable if it has either:**
- a **timed show event** (any show already booked), or
- an **all-day `NO SHOWS` block**.

Always query for both timed and all-day events on the target date — and, for density
judgment, adjacent dates. Same-night conflicts are hard stops; adjacent-night conflicts are
density warnings for Dan to weigh.

The email routines layer their own recommendation logic on top of this definition (e.g. adding
a Pass row when a Strong-tier show collides with a NO SHOWS block). That routine-specific
handling lives in `EMAIL_WORKFLOWS.md`; this file defines only what makes a date unavailable.

---

## Show-Goals Check — REINFORCED (hard pre-condition, gated on venues.tsv)

This check exists to answer one question: **is there an unsigned hat or book target for this
bill, right now, according to the actual signature ledgers** — not according to what an
eligibility file alone implies. Eligibility says an artist *could* be a target; only the
signature files say whether that target has already been closed out.

### Step 0 — Venue gate (#156)

Before doing anything else, look up the show's venue in `venues.tsv`'s **`Artist Interaction
Likelihood`** column:

- **`No`** — the rating rules: **no plan, no `BRING` line.** Wolf Trap Filene Center is the
  canonical `No` example (large pavilion/lawn seating, no backstage access), but the check reads
  the column, not the venue name. What gets written depends on the show date:
  - **Show date before 2027-01-01:** skip the entire check. Do not add a goals line, and do not
    write "no extra show goals" either — omit the section from the event description entirely.
  - **Show date 2027-01-01 or later:** run Steps A and B anyway and record the result as a
    choice or information line, not a plan (see *Hat and goals lines from 2027*, under Step C).
    The venue rating decides how loudly it is said; it no longer decides whether Dan is told
    what he has that could be signed.
  - **A meet-and-greet or VIP package that guarantees access** (Lake Street Dive at The Anthem)
    lifts the `No` for that show: treat the venue as `Maybe` for the check.
- **`Maybe` / `Yes` / `Unknown`** — run the full check (Steps A–C below) as normal. `Unknown`
  is treated the same as `Maybe`/`Yes` here — an unrated venue doesn't get the free pass; only
  an explicit `No` does. If a show's venue isn't in `venues.tsv` at all, treat it the same way
  (run the check) and flag the missing venue row for Dan.

This replaces the old hardcoded "Wolf Trap Filene Center is excluded by name" rule. The
exclusion is now a property of the venue's data row, so any other venue with the same
structural constraint gets the same treatment automatically once its `venues.tsv` row says
`No` — no playbook edit required.

For every show that doesn't gate out at Step 0 (and, from 2027, every `No` venue too), run all
three steps below before writing the show event's description, every time — including when
updating an existing event.

### Step A — Eligibility

Check the headliner and every named supporting act against:
- `data/show_goals/hat_eligibility.tsv` — `Yes`/`No` per artist, with `Basis` explaining why
  (female artist, female-fronted band, etc.). If an artist is missing from this file entirely,
  treat as unresolved — web search their gender/lineup rather than assuming `No`, and add the
  resulting row while you're there.
- `data/show_goals/autograph_books_eligibility.tsv` — `In APS` / `APS Page` / `In RHBS` columns.
  An artist can be eligible for hat, book, both, or neither.

### Step B — Signature ledger (the part that's easy to skip — don't)

For every artist that Step A marked eligible, cross-check the **actual signing ledgers**, not
just the eligibility file:
- `data/show_goals/hat_signatures.tsv` — canonical record of who has actually signed the hat.
  Matching happens on the `signer` column; an artist appearing here (in any attribution form —
  self, `of <band>`, `w/ <band>`) has already fulfilled the hat goal for that person. A "yes,
  eligible" from Step A plus a matching row here means **no target** — do not write a hat
  reminder line, regardless of how the eligibility file's `Basis` reads.
- `data/show_goals/book_signatures.tsv` — canonical record of who has actually signed RHBS or
  APS. Same matching logic; a signed entry closes out that book's goal for that artist even if
  `autograph_books_eligibility.tsv` still lists them as eligible (eligibility never expires;
  signing status does change).

A bill can have mixed results — e.g. three band members eligible, two already signed, one
still open. Only the open one(s) generate a reminder line.

### Step C — Write the result

- **At least one unsigned hat target found:** `BRING [artist name] is hat-eligible and unsigned
  — plan ahead` (or fold into the existing hat-reminder line format below).
- **At least one unsigned book target found:** `BRING RHBS -- [Artist] p.[N]` or
  `BRING APS -- [Artist] p.[N]` per the existing format.
- **Both found:** include both lines.
- **Nothing resolves** — either nobody on the bill is eligible for anything, or everyone
  eligible has already signed — write the line **`No extra show goals.`** into the event
  description. This is a deliberate, checked "nothing to do here," not silence. A blank goals
  section is ambiguous (did Claude check and find nothing, or just not check?); `No extra show
  goals.` removes that ambiguity for any future session reading the event back.

**This check cannot be satisfied by the eligibility file alone.** An artist can be permanently
`Yes` in `hat_eligibility.tsv` (eligibility is a fact about the artist, not a to-do item) while
having zero remaining target value because `hat_signatures.tsv` already shows them signed. Read
the eligibility file for *who to check*, then read the signature files for *whether that check
still resolves to an open target*.

### Hat and goals lines from 2027

Applies to a show dated 2027-01-01 or later. Earlier shows keep the Step C wording above.

Dan always wears a hat, hat #1 or hat #2. **Hat #1 is the fallback and is never a show goal.**
Hat #2 is the signing hat from 2027 (hat #1 closes with its 60th signer, Maggie Rose, on
2026-12-19). The hat line depends on the Step A/B result and the venue rating:

| Bill | Venue not rated `No` (or lifted by an M&G/VIP package) | Venue rated `No` |
|---|---|---|
| Unsigned hat-eligible performer | `BRING HAT #2 - [Artist] is hat-eligible and unsigned - plan ahead` (a show goal) | `HAT #2 IS A CHOICE - decide day of show: [Artist] is hat-eligible and unsigned ([Venue] is rated No for artist interaction, so no plan).` (not a goal) |
| No unsigned hat-eligible performer (nobody qualifies, or everyone eligible has already signed) | `WEAR HAT #1 - no hat-eligible performers on this bill` (not a goal) | same line (not a goal) |

- **`BRING HAT #2` is the only hat exhortation** and replaces `BRING HAT` everywhere. Book lines
  (`BRING RHBS` / `BRING APS`) are unchanged at a venue not rated `No` and follow Step C as
  written.
- **`HAT #2 IS A CHOICE` is for a `No` venue.** The rating still rules, so there is no `BRING`
  and no `plan ahead`; the line tells Dan the decision is his on the day, with hat #1 as the
  fallback. If the bill also has an unsigned book target, add it to the same line:
  `Book, if a chance comes up: APS p.[N] - [Artist] (unsigned).` Leave out an artist whose book
  goal is already closed, or say so in a few words ("already in APS p.[N]").
- **`WEAR HAT #1` is a wardrobe note, not a show goal,** so it does not stand in for
  `No extra show goals.` Where Step C calls for that line (a venue not rated `No` with no other
  goal), write both. At a `No` venue with nothing signable, write just `WEAR HAT #1`.
- **The merch caution line is untouched** and still never appears at a `No` venue.

### Step D — Unsigned items to bring (the bring list)

The items ledger (`data/items.tsv`) holds everything Dan owns from artists, signed or not. For
a show that passed the Step 0 venue gate, list the unsigned physical items from the acts on
the bill:

```
python3 tools/items/ledger.py bring --show YYYY-MM-DD
```

It matches the headliner and every supporting act, plus items tied to an act by an
`of <band>` attribution in the signature logs (a member's solo CD for the band's show).
It also lists a signed release of a joint billing that one of its principals has not signed
yet (a Blood Brothers CD signed by Mike Zito comes up for an Albert Castiglia show), marked
`signed, not yet by <name>`. The principals come from the `joint-set` rows of
`data/bill_annotations.tsv`.
Without a checkout, the same answer comes from reading `data/items.tsv` for rows with no
entry in `data/show_goals/item_signatures.tsv`.

- **The list is a prompt, not a decision.** Show Dan what came back and ask what, if
  anything, he wants to bring. There is no eligibility rule and no state to keep: an unsigned
  pick or setlist appears alongside an unsigned CD, and he chooses.
- **What he picks goes on the event** as one line at the top of the description:
  `Bring: [item]; [item]`, each item named the way he would look for it on the shelf
  (`Fat Cat Silhouette CD (Oliver Wood)`). Nothing is written to the ledger.
- **And into `data/show_goals/bring.tsv`**, which is what the site's ITEM badge reads:
  `python3 tools/items/ledger.py bring --show YYYY-MM-DD --approve N` once per chosen item,
  committed to `staging` like any other public data file. The badge is dashed on the upcoming
  show and turns solid when the same item gets a signature dated that night. Rows stay in the
  file after the show. `Bring: nothing` writes no row.
- **A `Bring:` line counts as a show goal.** When one is written, do not also write
  `No extra show goals.`
- **Nothing returned:** no line.
- **Asked and declined:** write `Bring: nothing`. It records that the question was asked, so
  the inbox triage nudge (the `live-shows-inbox` skill, Step 2d) does not raise the same show
  again, and it also stands in for `No extra show goals.`
- **Afterwards:** an item that came back signed is reported in the show notes and recorded
  by the `item-log` skill as a signature on the existing item. Past events are never edited.

Run it at event creation (Routine 1), whenever an upcoming event is rewritten, and on request.
`python3 tools/items/ledger.py bring` with no argument covers every upcoming show at once.
The inbox triage snapshot runs the same check for shows inside 14 days and nudges when an
event has no `Bring:` line yet, which catches items that entered the ledger after the ticket
was bought.

### Step E — What is already owned (DO NOT BUY AGAIN)

The merch table is where a second copy gets bought by mistake. For every show, list the CDs
and LPs already in the items ledger from the acts on the bill:

```
python3 tools/items/ledger.py owned --show YYYY-MM-DD
```

It matches acts the way Step D does, and counts every CD and LP: signed or unsigned, received
or still on order. Downloads, posters, shirts and everything else are left out. The command
prints the line ready to paste:

```
DO NOT BUY AGAIN: Oliver Wood - Always Smilin' (signed); Oliver Wood - Fat Cat Silhouette; Heart Is the Hero
```

- **It is automatic.** Nothing to ask and nothing to approve: write the line exactly as
  printed, directly under the `Bring:` and `BRING` lines, or first when there are none.
- **An item on the `Bring:` line is on this line too.** One says take it along, the other says
  do not buy another.
- **Nothing owned:** no line. It is not a show goal and does not replace
  `No extra show goals.`
- **Keep it current.** Run it at event creation (Routine 1) and whenever an upcoming event is
  rewritten. When a CD or LP is added to the ledger for an act with an upcoming show, rewrite
  that show's line in the same session. `python3 tools/items/ledger.py owned` with no argument
  covers every upcoming show at once.
- **It is only as complete as the ledger.** A disc that was never inventoried is not on it.

---

## Event Type 1 — Show Events

One timed event per confirmed show. Created in Routine 1 (ticket purchase) and updated in
Routine 2 (post-show notes), or on direct request from Dan at any time.

### Title

- Single electronic ticket, no other suffix: `[Artist]` (omit the count)
- Multiple tickets or PAPER/VIP: `[Artist] (N)`, `[Artist] (N PAPER)`, `[Artist] (N VIP)`
- VIP package: append `(VIP)`

### Start time — REINFORCED

Set by the **Doors Time Rule** in `EMAIL_WORKFLOWS.md`:
- **GA** (no assigned seat, including first-come "GA Seated" rooms): the event
  **starts at doors open**. Not show time.
- **Reserved seat or table:** starting at doors is fine. Starting at show time is also
  acceptable, but then the description must open with `Doors [time] / Show [time]`.

A blank doors time is never left as-is. Look it up (event page, then the venue defaults
below), and escalate as the show date nears, per that rule.

### Location — HARD RULE (read from `venues.tsv` Parking, never the venue Address)

The Location field feeds driving directions, so it must point to **where Dan actually parks**,
not the venue door. **Location comes from the `venues.tsv` Parking column (column 4). The
venue Address (column 2) goes in Location only when Parking says the parking is on site.**
The 9:30 Club event for They Might Be Giants (2026-11-22) got the venue address in Location
even though its Parking cell names a lot; that is the failure this section exists to stop.

Read the venue's Parking cell fresh from `venues.tsv` every time (never from memory or from an
earlier event at the same venue), then apply the first case that matches:

1. **Parking begins `On site`, or says the lot is on site** (Birchmere, Wolf Trap, Jammin'
   Java, Hank Dietle's, and so on) → Location = the venue street **Address** (column 2). The
   on-site lot and the venue door are the same drive.
2. **Parking names a separate lot, garage, field or street** → Location = that parking place,
   cleaned up:
   - Keep the street address and drop lot names, prices and validation notes on either side
     of the em-dash. `Gott's Court Garage — 25 Calvert St, Annapolis, MD 21401` →
     `25 Calvert St, Annapolis, MD 21401`. `1325 G St NW, DC 20005 — 24hr lot, validate…` →
     `1325 G St NW, Washington, DC 20005`.
   - **A Parking value with no street number is still a lot, never a reason to fall back to
     the venue address.** Use the place itself with the city and state added:
     - 9:30 Club, Lincoln Theatre, The Atlantis, DC9 → `9th St NW Maury Wills Field, Washington, DC`
     - The Anthem, Union Stage, Pearl Street Warehouse → `L'Enfant Promenade SW, Washington, DC 20024`
   - Several lots listed (`X or Y`, primary and secondary) → use the first one listed.
3. **Parking is `Street parking…`** with no lot named → Location = the venue street Address
   (Dan parks on the street around the door). Do not use the venue name alone.
4. **Parking is blank, or the venue has no `venues.tsv` row** → **stop**. Do not save the
   event with a guessed Location and do not fall back to the venue address. Ask Dan where he
   parks, then add the answer to the venue's Parking cell (`staging`) so the next event reads
   it from data.

Location is always a street address or a named parking place with city and state. A bare
venue name (`The Anthem, Washington DC`, `Rams Head On Stage, Annapolis MD`) is never a valid
Location, and neither is a blank one: every show event must have a Location, and a missing or
wrong Location is a defect on the same footing as a missing calendar event (see
`EMAIL_WORKFLOWS.md` Routine 1 Step 8).

**Pre-save Location check (mandatory on every create and every update of a show event).**
Before calling `create_event` or `update_event`, and again on the read-back afterwards:

- Write down the venue's Parking cell, which case (1–4) it falls under, and the Location that
  case gives.
- Compare it with the Location you are about to save. For a case 2 venue, the Location must
  **not** contain the venue's street Address or start with the venue's name; if it does, it
  is wrong, so fix it before saving. Watch for the `Venue: [Name], [street address]`
  description line: that line is the one place the venue address belongs, and it is easy to
  copy into Location by mistake.
- After the call, read the event back and confirm the saved Location matches. A mismatch on
  read-back gets fixed immediately, the same as a wrong start time.

Whenever an upcoming event is opened for any reason, run the same check and fix a wrong
Location then, as with the Venue line below.

**Description must carry the venue address whenever Location isn't the venue door — REINFORCED.**
This is the other half of the same rule, and it is the half that has actually drifted in
practice (most recently the DC9 event): when Location is set to a parking-lot address per the
"WITHOUT on-site parking" case above, add a `Venue: [Name], [street address]` line to the event
Description, using `venues.tsv` column 2 for the address. Do this every time the description is
written or touched — on create, and on every subsequent update — not just the first time. A
description that was only ever patched for Location and never got the Venue line is still
non-compliant; fix it the next time the event is opened for any reason, not just when explicitly
asked to. Venues WITH on-site parking need no separate Venue line in the Description — Location
already **is** the venue address, so nothing is lost.

### Description

```
Bring: [item]; [item]                 <- only what Dan chose from the unsigned items for this
                                          bill (Show-Goals Check, Step D)
DO NOT BUY AGAIN: [title]; [title]    <- every CD and LP already owned from the acts on the
                                          bill (Show-Goals Check, Step E); omit when none
BRING RHBS -- [Artist] p.[N]          <- only if in autograph book, not yet signed
                                          (see Show-Goals Check above for the full procedure)
BRING HAT #2 - [Artist] is hat-eligible and unsigned - plan ahead
                                      <- 2027+ shows only; replaces the older BRING HAT wording
HAT #2 IS A CHOICE - decide day of show: [Artist] is hat-eligible and unsigned ([Venue] is rated No ...)
                                      <- 2027+ shows at a `No` venue with an unsigned hat target
WEAR HAT #1 - no hat-eligible performers on this bill
                                      <- 2027+ shows with no unsigned hat target, any venue;
                                          a fallback note, not a goal (see Hat and goals lines from 2027)
Venue: [Name], [street address]       <- only if Location is the parking lot, not the venue
                                          door (see Location rule above); omit for on-site-
                                          parking venues, where Location already is the address

[Order # / Ref] ([Ticketer])
Ticket access: [method]
[Supporting act line if applicable]
[Any special notes]

[Seat / GA info]
Doors: [time] / Show: [time]

High ticket cost -- cool it on merch tonight   <- face value >= $100, NOT VIP, NOT a venue rated `No`
```

**No price data — HARD RULE (every event type).** No calendar event description carries a price
or payment detail: no face value, fees, order total, card or payment method, and no spend of any
kind (parking, food, merch). In practice, no dollar amounts. Cost lives in the private repo
(`current_private.tsv`, `spending.tsv`), never on the calendar. The `[Order # / Ref]
([Ticketer])` line stays, because the order or confirmation number settles a dispute over a
scanned ticket, and so does `Ticket access`. The merch caution line is still computed from
the face value, but the event states no amount. Before every create or update, scan the
description for a `$`; if one is there, remove it before saving, and confirm on the read-back.
Whenever an upcoming event is opened for any reason, remove any price data already in it.

**Show-goals lines** — run the full check above (Step 0 venue gate, then Eligibility →
Signature ledger → Write the result for any venue that doesn't gate out) for every show event,
whether newly created or being updated. Do not rely on memory of a prior pass over the same
artist; the signature ledgers change over time (an artist can go from unsigned to signed between
when Dan buys a ticket and when Claude builds out the event description weeks later), so re-run
the check fresh each time the description is written.

**Merch caution line:** add only when face value per ticket ≥ $100, AND not VIP, AND the venue's
`Artist Interaction Likelihood` is not `No`. Evaluated per ticket — never on the order total for
multi-ticket orders.

### Reminders

24 hours (1440 min) and 3 hours (180 min) popup.

### Venue timing defaults

| Venue | Doors | Show | Notes |
|-------|-------|------|-------|
| The Birchmere | 5:00 PM | 7:30 PM | GA; seating begins 6:30 PM; always free parking |
| Hamilton Live | 6:30 PM | 8:00 PM | Paid parking |
| Rams Head On Stage | 1 hr before show | -- | -- |
| Wolf Trap Filene Center | -- | -- | Use ticket for times |

"An Evening With" billing means no supporting act.

### Updating a show event (Routine 2 — post-show)

Append setlist info to the existing event. Never append spending or any dollar amount
(No price data rule above); spending goes to `spending.tsv` only. Upcoming or same-day events only —
never past shows. Run the pre-save Location check above on every update, and fix the Location
and the Venue line if either has drifted.

---

## Event Type 2 — NO SHOWS Blocks

All-day or multi-day calendar events marking periods when no tickets should be bought —
travel, family commitments, recovery time, or voluntary show-density limits.

- **Always all-day or multi-day** — never a timed event.
- **Title:** `NO SHOWS`.
- **The block carries a note explaining the reason** in its description (e.g. "out of town",
  "Beach Week", "rest — too many recent shows"). The reason is for Dan and for the
  conversation only: the email routines never copy a block's reason or dates into a public
  file. A calendar-conflict Pass row carries the `block` reason tag and nothing more.
- Created on request from Dan. The email routines never create NO SHOWS blocks — they only
  read them during availability/conflict checks.

A date covered by a NO SHOWS block counts as unavailable (see Calendar Availability above).

---

## Event Type 3 — Ticket Purchase (On-Sale) Events

Timed reminders that fire just before tickets go on sale. Created in Routine 3 (Case B — a
specific future on-sale time is given), Strong-tier artists only, after the conflict check —
or on direct request from Dan at any time.

### Title

`ON SALE: [Artist]`

### Timing — REINFORCED

- **Start time = exactly 5 minutes BEFORE the tickets go on sale.** The event must lead the
  on-sale moment so Dan is in front of the purchase page before the queue opens.
- Duration: 15 minutes.

### Description — REINFORCED

Must include a **deep-link purchase URL** — the direct link to the specific event's purchase
page on the ticketing platform, not a venue homepage or a generic search.

```
[Deep-link purchase URL]
Pre-sale code: [CODE]    <- only if present
```

No ticket prices, fees or parking costs in the description (see the **No price data** rule under
Event Type 1).

If the only link available is a redirect / email-tracking URL, resolve it to the real venue
ticketing-platform event URL and present it to Dan for confirmation before committing the event.

### Reminders

24 hours and 5 minutes.

---

## Cross-References

- `EMAIL_WORKFLOWS.md` — when each event is created/updated within the five inbox routines.
- `venues.tsv` — Parking column (4) is the source for the Location of every show event
  (Address, column 2, only when Parking says on site); `Artist
  Interaction Likelihood` column (13) gates the Show-Goals Check (#156).
- `data/show_goals/hat_eligibility.tsv` + `data/show_goals/hat_signatures.tsv` — hat half of the
  Show-Goals Check.
- `data/show_goals/autograph_books_eligibility.tsv` + `data/show_goals/book_signatures.tsv` —
  book half of the Show-Goals Check.
- `AGENTIC_WORKFLOWS.md` — architectural overview of calendar integration.
