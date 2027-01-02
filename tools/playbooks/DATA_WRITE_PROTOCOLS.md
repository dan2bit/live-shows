# DATA_WRITE_PROTOCOLS.md

Canonical rules for every file write in the live-shows system. All agentic sessions
(Inbox+Data, Site+Repo, Strategy) follow these. `EMAIL_WORKFLOWS.md` and
`AGENTIC_WORKFLOWS.md` reference this file rather than restating rules inline.

---

## ⚠️ CRITICAL — Private data boundary

The MCP token can write to **both** `dan2bit/live-shows` (public) and
`dan2bit/live-shows-private` (private). That is a hazard, not a convenience.

**Hard rules — no exceptions:**

1. A private file is a commit to the **repository** `dan2bit/live-shows-private`, at
   that repo's **root**. It is never a path inside `dan2bit/live-shows`.

2. **NEVER** create, in `dan2bit/live-shows` (public): any path under
   `live-shows-private/`, any file matching `*_private.tsv`, or any file matching
   `*_caps.tsv`. These are gitignored and the CI guard (`private-data-guard.yml`)
   will reject them — but the responsibility is yours first.

3. Throughout these docs, private files are written as
   **`dan2bit/live-shows-private → <file>`**. The `→` means "the file `<file>` at the
   root of the `dan2bit/live-shows-private` repo." If you ever find yourself about to
   write a path that looks like `live-shows-private/<file>` inside the public repo,
   **STOP** — that is the leak pattern that caused the 2026-06-27 incident.

4. A show's public fields and its private fields are **two separate commits to two
   separate repos**, never one commit.

---

## When the private repo is unreachable — retry, then re-route

Not every session can reach `dan2bit/live-shows-private`. A session linked to Dan's Mac
uses the GitHub server there, whose token covers both repos. A cloud-only session
(a scheduled run, a phone-started task, another Claude app) reaches GitHub through the
account-level connection, which may cover the public repo alone. This applies to every
routine and every conversational task that owes a private write: `current_private.tsv`,
`potential_private.tsv`, `fast_track_caps.tsv`, `spending.tsv`, `history_private/`.

**Never, whatever else fails:**

- Put a private field anywhere in the public repo to "park" it: not a file, a commit
  message, an issue, a PR, a comment or a script's output. CI logs are public too.
- Drop the private write silently, or report the routine as complete without saying it
  is owed.
- Guess a value you could not read. A decision that depends on private data waits.

**Step 1 — Confirm it is really unreachable, and retry once.**
A failed read is not proof. An unauthenticated request to a private repo returns 404
even when the repo exists. Check which GitHub tools the session has; if there is a
second route (the Mac's GitHub tools as well as the workspace's own git), try the other
one. For an error that looks transient (timeout, 5xx, a stale blob SHA), re-fetch and
retry the same write once. Do not loop.

**Step 2 — Do the public half anyway.**
The public commit never depends on the private one succeeding. Write the public fields
to `staging` as usual. The exception is any step that must **read** private data to
decide what to do: a resale offset (Routine 6), the `in-page purchase` marker check
(Routine 1), a budget or spending total. Hold those steps and list them as owed; do not
substitute an estimate.

**Step 3 — Hand the private half off in the activity log draft.**
The Gmail draft lives in Dan's mailbox, so it is the one safe place to carry private
values. Add `[PRIVATE-PENDING]` to the draft's subject and a block in its body with one
entry per owed write:

- target: `dan2bit/live-shows-private → <file>`
- operation: append a row, replace a row, or delete a row
- key: copied verbatim from the public row just written (`Show Date` + `Artist` for
  `current_private.tsv`, `Artist` + `Date` for `potential_private.tsv`)
- the full row, every column in file order, or the exact cells to change
- source: the Gmail thread id of the receipt or note the values came from
- any held step from Step 2, and what it is waiting to read

If the draft cannot be created either, give the same block to Dan in the conversation.
Apply `processed` to the source thread as usual: the pending draft is now the tracker,
and reprocessing the email would duplicate the public half. Say plainly in the closing
message that private writes are owed and where they are recorded.

**Step 4 — Apply from a session that can reach the private repo.**
Any session with private access checks for owed work at start:
`subject:PRIVATE-PENDING` in drafts. For each entry:

1. Fetch the private file fresh and check the write is not already there (match on the
   key). An entry already applied is skipped, not written twice.
2. Check the key still matches the public row byte for byte; if the public row has
   changed since, use its current key and note the difference.
3. Apply it as its own commit to the private repo's `main`, then verify the pushed blob
   against the intended content.
4. Finish any held step from Step 2 now that the data can be read.
5. Change the draft's subject from `[PRIVATE-PENDING]` to `[PRIVATE-APPLIED]` and add
   the commit ids, so the search comes back empty when nothing is owed.

**If no pending draft exists** but a public commit clearly has no private twin (a
Routine 1 purchase with no `current_private.tsv` row, an attended show with no
`spending.tsv` row), rebuild the entry from the source email and the public commit, and
tell Dan it was reconstructed rather than handed off.

---

## Character set — ASCII punctuation only

**Never write curly/typographic punctuation into any data file.** TSV rows, JSON
values, and issue bodies that feed the pipeline must use ASCII equivalents:

| Use (ASCII) | Not (curly/typographic) |
|---|---|
| `'` apostrophe / single quote | `‘` `’` |
| `"` double quote | `“` `”` |
| `-` hyphen | `–` en dash, `—` em dash |
| `...` | `…` ellipsis |
| `x` (e.g. `seen 2x`) | `×` multiplication sign |

Why: canonical keys and machine-managed columns use ASCII, so a curly variant
silently orphans a match or gets rewritten by CI. A hand-typed `Daniel Donato’s`
in a Prev/Next bracket (2026-07-23) was normalized to `Daniel Donato's` by the
reconciler on the next run — harmless there, but the same mismatch in an Artist
key would orphan a private-sidecar row or a goal-badge join. Editors and phone
keyboards autocorrect `'` and `-` to curly forms — paste as plain text and
sweep the row before committing.

Applies to: the public and private TSVs, `config.yaml`, the JSON index sources,
and the `Photo:` / `Playlist:` issue titles the close workflows parse. Prose
docs (`.md`) are exempt — only pipeline-consumed data must stay ASCII.

---

## Warn-only CI guards — how the warnings actually surface (#204)

`data-hygiene.yml` runs three read-only scans on every push to `main` that touches
data or code paths, plus manual `workflow_dispatch`:

- `scripts/check_ascii_punctuation.py` — the ASCII rule above
- `scripts/check_name_drift.py` — artist-name near-collisions, near-miss drift,
  alias coverage (via `name_forms.py` + `recommend_aliases.tsv`)
- `scripts/check_evergreen.py` — issue refs / leading changelog dates creeping back, and the owner named in any `.py` file
  into forker-facing code comments

**Commits are never blocked.** All three always exit 0; findings are GitHub Actions
`::warning` annotations only. The staging → auto-promote pipeline is unaffected.

**No notifications on warnings.** Because every run reports "success," GitHub sends
no email or ping — it only notifies on *failures*. Warnings are visible only when
you look: the Actions tab run summary (annotation boxes), or the commit's checks
view. Practical implication: drift accumulates silently between looks. Sessions
doing data work should glance at the latest `data-hygiene` run at session start;
Dan sees warnings only by opening a run.

**Running locally** (repo root; only non-stdlib dependency is `pyyaml`):

```
pip install pyyaml
python scripts/check_ascii_punctuation.py
python scripts/check_name_drift.py
python scripts/check_evergreen.py
```

Or on demand in CI: Actions → data-hygiene → Run workflow (`workflow_dispatch`).

**Escalation path if warn-only proves too passive:** add a `--strict` flag to the
scripts (exit 1 when warnings exceed a threshold) — failed runs DO trigger GitHub
notifications, with no other configuration. Note that even a failing `data-hygiene`
run would not block anything by itself: it runs on `main` *after* promotion. Making
it truly blocking would mean retargeting the workflow at `staging`/PRs and adding it
to the required status checks — a deliberate redesign, not a flag flip.

---

## Commit targets

| File / type | Branch | Repo |
|---|---|---|
| Public TSVs (`live_shows_current.tsv`, `live_shows_potential.tsv`, `fast_track.tsv`, `artists.tsv`, etc.) | `staging` | `dan2bit/live-shows` |
| Private sidecar TSVs (`current_private.tsv`, `potential_private.tsv`, `fast_track_caps.tsv`, `spending.tsv`) | `main` | `dan2bit/live-shows-private` |
| `index.html` | `staging` | `dan2bit/live-shows` |
| `app.js`, `recommend.js`, `styles.css` | `staging` (small fixes) or PR branch based on `staging` (logic changes) | `dan2bit/live-shows` |
| Python / shell scripts | PR branch based on `staging`, merged back to `staging` | `dan2bit/live-shows` |

`auto-promote.yml` fires on every push to `staging`, re-runs the private-data guard,
and fast-forwards `main` if clean. Nothing is pushed to `main` directly.

**`push_files` promotes like any other push:** the multi-file Git Data API fires
the `push` trigger on `staging` and auto-promote carries the batch — no follow-up
commit needed (verified live 2026-08-24; an earlier belief to the contrary is why
older history shows trailing "nudge" commits).

**Batches (3+ files): one `push_files` commit — never N sequential commits
(2026-07-26).** N sequential pushes spawn N auto-promote runs and N chances to race
a main-side PR merge. The #122 cull went out as 13 sequential commits just as PR
#198 merged into `main`: the diverged fast-forward failed, and auto-promote's
reset-on-failure handler force-reset `staging` back to `main`, discarding all 13
staging commits mid-batch (recoverable that day only because the batch was
reproducible; an in-page edit caught in the same window would have been silently
lost). One `push_files` commit is a single push with near-zero race surface — and
it reads as one change in history instead of thirteen. This also
covers deletions: build the batch as a single tree update.

**Multi-file same-show commits — bundle them, don't sequence them (2026-07-19).**
When a single show update touches more than one file that the same CI check
cross-references (the clearest case: Routine 2's `live_shows_current.tsv` +
`artists.tsv`, both read together by `scripts/build_artist_index.py` /
`scripts/audit_times_seen.py`), commit the related files **together in one
`push_files` call**. Do not commit them as separate sequential `create_or_update_file`
calls for the same show.

Sequential single-file commits create a real window where `main` — and any CI check
that fires on push to `main` — sees one file updated and its sibling not yet. This
isn't hypothetical: on 2026-07-19, `artists.tsv`'s Times Seen bump for the Trombone
Shorty & Orleans Avenue show promoted to `main` (run #34) *before* the sibling
`live_shows_current.tsv` commit marking that show `attended` promoted (run #35).
`audit-times-seen.yml` fired on run #34 against a `live_shows_current.tsv` that still
showed the show as `upcoming`, so the ledger didn't count it yet — Trombone Shorty &
Orleans Avenue and The War and Treaty both looked like false overcounts for the ~13-16
seconds between the two promotions, self-resolving once run #35 landed. Bundling the
two commits would have closed that window entirely: `main` only ever advances by
fast-forward, and a `push_files` commit lands both files on `main` in one push, so
the audit only ever sees the fully-reconciled state.

**Evergreen commentary on forker-facing surfaces (2026-07-27, #72 pass A).** Code
comments, docstrings, and workflow header comments in the forker-facing files
(`app.js`, `recommend.js`, `artist-modal.js`, `index.html`, `styles.css`,
`config.yaml`, `tools/research/graph/artist-graph.html`, `scripts/*.py`,
`.github/workflows/*.yml`) must NOT carry `#NNN` issue references or incident
dates — write the comment so it stands on its own, and when its origin story is
load-bearing, add the design's row to `docs/ISSUE_LOG.md` in the same commit and
point there. This applies at WRITE time to every new comment a session adds. A
warn-only CI check (#204) backstops drift. `tools/` playbooks (including this
file) and the private repo are exempt — issue refs there are working shorthand.

**No named owner in script code.** Every `.py` file in the repo, wherever it lives
(`scripts/`, `tools/`, anywhere else), must not name the site's owner in a comment,
a docstring or a string literal - including the "per <name>" form. A fork has a
different owner, so the name is as stale there as an issue number. Write it
impersonally ("a passed show does not...", "hand pins are law"); where a person has
to be mentioned, say "the owner". Do not add the name to code without the owner's
confirmation. `check_evergreen.py` enforces this from `site.owner_name` in
`config.yaml` (blank turns the rule off) and fails a push that adds one. Where the
name is the data a script matches, read it with `hygiene_report.owner_names()`; as
a last resort end the line with `# evergreen: owner-name-is-data`. Playbooks,
skills and other prose are out of scope.

**PR branches base on `staging` and merge back into `staging` — never `main`
(2026-08-17).** Squash+merge then lands on the guarded branch: the push fires
auto-promote, the private-data guard re-runs over the merged tree, and `main`
fast-forwards if clean. Under this flow every PR passes through the guard on
its way to `main`, and `staging` is only ever ephemerally behind `main` (the
seconds a promote is in flight) — the discarded-commit failure mode below
cannot open at all.

**If a merge does land directly on `main` anyway** (hotfix, habit), the damage
is deferred and silent: nothing errors at merge time, but the NEXT data commit
pushed to the now-stale `staging` diverges it, auto-promote's fast-forward
fails, and the reset-on-failure handler force-resets `staging` back to `main`
— **silently discarding the just-pushed commit** (exercised 2026-08-17 with a
fetch-TSV refresh commit; recovered only because the local clone still held
it, and the content was regenerable). The recovery reflex, every time, same
sitting as the merge:

```
git fetch origin && git push origin origin/main:staging
```

Sessions should also verify `staging` is not behind `main` before any staging
write (the API is authoritative — a sandbox `git fetch` can serve stale refs).

---

## Bot-commit deploy-key pattern — `promote` remote, fetch/rebase, and the unstaged-changes trap

Several CI workflows write their own output back to the repo past `main`'s branch
protection: `daily-page-watch.yml`, `weekly-hftb-diff.yml`, and
`potentials-maintenance.yml` all follow the same shape — add a deploy-key remote
named `promote` (`git remote add promote git@github.com:${GITHUB_REPOSITORY}.git`,
authenticated via the `PROMOTE_DEPLOY_KEY` secret, which bypasses branch protection
the way the ordinary `GITHUB_TOKEN` cannot), commit the job's own output, then
`git fetch promote staging` + `git rebase promote/staging` + `git push promote
HEAD:staging` in a retry loop (5 attempts, backoff) to land cleanly even if another
writer moved `staging` in the meantime. `auto-promote.yml` uses the same `promote`
remote for its own `staging` → `main` push, with no fetch/rebase since it only ever
fast-forwards.

**`promote` is a remote name, not a branch.** `git remote add promote <url>` is
freshly re-added every job (no state carries between runs), so `git fetch promote
staging` always reports `* [new branch] staging -> promote/staging` on the first
fetch of the job — that line is boilerplate on every successful run and is not a
diagnostic signal for anything. `promote/staging` is the standard git name for
"the `staging` branch, as seen through the `promote` remote" (the usual
`<remote>/<branch>` remote-tracking-ref convention), nothing more.

**The real trap: `git rebase` refuses outright on ANY unstaged working-tree
change, not just a real conflict.** `error: cannot rebase: You have unstaged
changes` fires before git ever evaluates whether the rebase would actually
conflict — it is a precondition check on a clean tree, not a conflict report. A
workflow's own script only ever needs to have written the paths it explicitly
`git add`s before the commit; anything else left modified-but-uncommitted in the
working tree (from checkout-time normalization or any other source, not
necessarily the script) trips this refusal, and the log reads exactly like "a
real conflict" per the workflow's own `echo` — the message text does not
distinguish the two cases, so don't take "rebase conflict... bailing" in a log at
face value as proof of a genuine competing edit.

**The fix, already proven in this repo: `git checkout -- .` immediately after the
commit, before the fetch/rebase loop.** `potentials-maintenance.yml` has carried
this line from early on. `daily-page-watch.yml` and `weekly-hftb-diff.yml` were
both missing it — confirmed as the cause of a `daily-page-watch` run failing
2026-09-22 with exactly this "unstaged changes" refusal — and were corrected to
add it in the same position. Any new workflow written against this same
add-commit-fetch-rebase shape should include this line from the start; a bot
commit step that stages specific paths and then rebases without discarding
everything else first is an incident waiting on whatever else the working tree
happens to be carrying that run.

---

**SHA discipline:** Always fetch a fresh blob SHA immediately before every
`create_or_update_file` call. Never reuse a SHA from earlier in the session.

**Validation-trust rule (hard constraint, root-caused 2026-09-22).**
`create_or_update_file` has a proven defect: it can silently drop a tab
character when writing multi-line TSV content that contains runs of
consecutive empty/dash fields, so the git blob that actually lands does not
always match the content passed to the tool. `get_file_contents` does not
reliably surface this discrepancy on read-back either — reading the file back
through the same API can return something that looks plausible without
matching the real object. Practical consequence: "validate a local copy, push
via `create_or_update_file`, confirm via `get_file_contents`" is NOT a closed
loop for these two TSVs — it can validate one artifact and confirm a
different one while the real pushed object stays broken. This produced two
separate silent corruptions on `live_shows_potential.tsv` in one session
before being root-caused.

**The only proven-reliable check:** after every push to `live_shows_current.tsv`
or `live_shows_potential.tsv`, do a real `git fetch <commit-sha>` against
`https://github.com/dan2bit/live-shows.git` (plain network access to
github.com works from a sandboxed shell in this environment, confirmed
2026-09-22 — no repo credentials needed for a fetch) and run the actual
validator (`validate_current.py` / `validate_potential.py`) against that
freshly-fetched tree. Not a copy. Not a sibling file believed to be identical.
Not a `diff` against something else claimed to already be validated — a diff
only proves two things match each other, not that either one is correct. Do
this every time, before considering the write done. Real `git push` is not
available (no push credentials are configured in this environment), so the
Contents API remains the only write path; this fetch-and-validate step is the
compensating check for a known-defective write path, not a substitute for
fixing it.

### In-page UI writes (authenticated browser)

The in-page editor (`handleDecisionChange`, `handleRevoke`, `saveEdit`, `commitConfig`)
also writes to the public repo via the GitHub Contents API. These writes previously
targeted `main` directly, which broke when branch protection was enabled (issue #111).

The fix: `app.js` reads `site.data_branch` from `config.yaml` via the `dataBranch()`
helper and passes it as `branch:dataBranch()` in every public-repo PUT body. This
fork sets `site.data_branch: staging`; forks without a staging pipeline omit the key
and get the `'main'` default.

**Implication:** in-page edits (decision changes, notes, revokes, config) land on
`staging` and auto-promote to `main` via CI — the same pipeline as MCP data commits.
Private sidecar writes (`_savePrivateSidecar`) are unaffected: they target the private
repo's `main` directly, which has no branch protection.

---

## `live_shows_current.tsv` write protocol

**19 columns — no exceptions.** `validate_current.py` enforces this.

**SENTINEL RULE (hard constraint, backfilled repo-wide 2026-09-22, VIP/Group
exception closed the same day): every empty/unknown cell in this file is a
literal `-` character, with ONE exception — `VIP` (col 10) and `Group` (col
11) use `Y`/`N` instead of `-`/blank, because they are true booleans with no
"unknown" state, and `N` is exactly as unambiguous a "not this" marker as `-`
is elsewhere. There is no semantic distinction between "blank" and either
sentinel anywhere in this schema — all three (`-`, blank, and an omitted
flag) meant the same "unknown/not set" thing before this rule, which is
exactly the problem: `validate_current.py`'s `VALID_FLAGS = {"N", "Y"}` now
makes blank a validation error for those two columns too, matching how every
other column already treats blank as a defect-shaped state rather than a
legitimate value. This closes what was originally carved out as a
documented exception (2026-09-22 morning) once it became clear the same
reasoning applied: Dan confirmed there's no case-by-case value to preserving
blank over an explicit flag, and the rare purchase-time change (adding a
group ticket, upgrading to VIP, selling a spot back down) is fully supported
by flipping `Y`/`N` in place, same as any other field edit. Cols 13 (Setlist
URL) and 16 (Playlist URL) remain the two `validate_current.py` actively
enforces as `-`-or-blank for upcoming rows specifically, but the rule is not
limited to those two — every column follows it, VIP/Group included, each in
its own vocabulary (`-` for free-text/reference columns, `Y`/`N` for the two
booleans). Build a new or edited row from a positional field-array
(header-name-indexed dict → `'\t'.join()`), setting every field explicitly
— `'-'` as the default for ordinary columns, `'N'` as the default for VIP
and Group; a field simply omitted from the dict silently becomes `''`,
which is exactly the defect this rule exists to prevent. MCP trailing-tab
stripping collapses empty trailing columns and shifts content into the
wrong column; the sentinel prevents this by never leaving a cell for
stripping to collapse.

**Public/private split (PR #59):** The public file carries only denormalized flags
(`Seat Type`: `GA`|`Seated`; `VIP`: `Y`/`N`; `Group`: `Y`/`N`), show metadata, public
Notes / Memories, and Photo URL. All financial and seat detail lives in the private
sidecar.

| Public (`data/live_shows_current.tsv` → `staging`) | Private (`dan2bit/live-shows-private → current_private.tsv`) |
|---|---|
| Artist, Supporting Artist, Venue Name, Show Date, Venue Event URL, Ticket Access, Seat Type, VIP, Group, Status, Notes / Memories, Setlist.fm URL, Photo URL, Playlist URL, Match Type, Artist Interaction | Seat Info / GA, Ticket Quantity, Face Value (per ticket), Fees, Total Cost, Purchase Date, Food & Bev, Parking, Merch, Private Notes |

**Key:** `Show Date` + `Artist` — used by `mergePrivateData()` in `app.js` to join the sidecars at runtime.

---

## `history/<year>.tsv` + `history_private/<year>.tsv` write pattern (#277)

Attended rows migrate out of `live_shows_current.tsv` **per show, once terminal**
(setlist + playlist present, no open playlist/photo issue) via
`scripts/rollover.py --terminal` — a LOCAL two-repo operation run monthly
(ANALYSIS_WORKFLOWS Workflow 1 pass C). Never CI: the public repo's Actions
deliberately hold no private-repo credential.

**Year-end relaxation:** once a show's calendar year has ended, its row needs only
the setlist to migrate - a blank Playlist URL and an open playlist/photo issue no
longer hold it back, so `history/<year>.tsv` is complete when the year flips even if
the video backlog is not. The writers follow the row: `close_playlist_issue.py`
falls back to `data/history/<year>.tsv` when the show has left current, and the
photo pipeline already resolves rows across both files.

- **Public half:** rows convert to the 10-col history schema (`Show Date | Artist |
  Supporting Acts | Venue | Setlist.fm URL | Playlist URL | Photo URL | Match Type |
  YT Title | Notes / Memories`) and append to `data/history/<year>.tsv` → commit to
  `staging`.
- **Private half:** the twin rows move from `dan2bit/live-shows-private →
  current_private.tsv` to `dan2bit/live-shows-private → history_private/<year>.tsv`
  (same repo, same 12-col schema, keyed `Show Date` + `Artist`) → commit to the
  private repo's `main`.
- **The two halves are one operation.** A public-only migration permanently orphans
  the private twin — selection is driven by current, so no later run can find the
  show again to archive it. rollover.py therefore refuses real runs without the
  private repo unless config.yaml declares `features.private_data: false`.
- **Post-migration routing:** notes on migrated rows edit in-page via the
  `history:<year>` fileKey; private columns merge from `history_private/<year>.tsv`
  (the third join in `mergePrivateData()`). The Attended tab renders the union of
  current attended rows + `history/<ATTENDED_YEAR>.tsv`, and `history_years`
  self-extends each January — there is no year-end config or code edit.
- **Manual appends** to either history file follow the house TSV rules: plain
  tab-joined lines, LF endings, never the csv module, fresh SHA before every write.

---

## Purchase sequence (#152) — who writes what

A ticket purchase enters the system two ways — the site's 🎟 bought modal or Routine 1
(email receipt). Both converge on one invariant: **clients (browser or routine) do
simple appends and private keyed deletes; the CI reconciler owns ALL derived public
state.** Neither the browser nor the routine performs the remove/re-sort/recompute
transaction by hand.

| Action | 🎟 modal | Routine 1 (email) | CI reconciler |
|---|---|---|---|
| Append public row → `live_shows_current.tsv` | step 1 (`staging` via `dataBranch()`) | Step 5 (`staging`) | — |
| Append private cost row → `current_private.tsv` | step 2 (verbatim keys + `in-page purchase YYYY-MM-DD` marker) | Step 5 (verbatim-key rule) | never (public repo only) |
| Remove potentials row + re-sort | never | verify only | ✓ exact Artist + first ISO date |
| Recompute Prev/Next brackets (future Buy/Choose) | never | verify only | ✓ |
| Remove `fast_track.tsv` row | never | verify only | ✓ exact Artist |
| Delete `potential_private.tsv` row | step 3 (line-preserving) | Step 6 if not in-page | never |
| Delete `fast_track_caps.tsv` row | step 4 (line-preserving) | Step 7 if not in-page | never |
| Calendar event | never | Step 4 (mandatory) | — |

**Mechanics and rules:**

- The reconciler is `scripts/reconcile_purchases.py`, run by
  `potentials-maintenance.yml` (before the prune) on every push to `main` touching
  `live_shows_current.tsv` or `live_shows_potential.tsv`; it commits to `staging`
  with the #142 retry loop. Idempotent; silent no-op when there is nothing to do.
- **Exact keys only.** The reconciler never normalizes — identity guessing is a
  client/display concern. A billing-name or date-string mismatch is a silent no-op;
  whoever notices cleans up manually and logs the key mismatch.
- **The both-lists window is legitimate.** Between the public append and the
  reconciler's promoted commit, the show exists in `live_shows_current.tsv` AND
  `live_shows_potential.tsv`; the site renders "🎟 purchased — reconciling…" locally.
  Do not "fix" this window by hand.
- The `in-page purchase YYYY-MM-DD` marker in the sidecar's Private Notes is Routine
  1's dedup switch (`EMAIL_WORKFLOWS.md` → Routine 1 Step 1b): marker present means
  verify-and-enrich, never re-append.
- Forks with `features.private_data: false`: the modal runs the public append only —
  the show move and the reconciler tidy-up are independent of the cost sidecar.

---

## Listing a ticket for sale — who writes what

A ticket that has been bought and is now offered for resale (a paper ticket handed
over by email, or a listing on a resale platform) leaves `live_shows_current.tsv` the
moment it is listed, not when it sells. An `upcoming` row says the show is on the
schedule; while the ticket is for sale that is no longer true, and nothing removes
the row automatically — the reconciler derives its state from current rows and never
edits that file. A stale row keeps feeding the Prev/Next brackets of every Buy and Choose row and
keeps the night blocked, which is exactly what listing the ticket was meant to undo.

**Trigger:** Dan says a ticket to an upcoming show is now for sale (or a listing is
created in conversation). Not Routine 6 — that fires when the ticket has *sold*.

| Step | Write | Where |
|---|---|---|
| 1 | Remove the show's `upcoming` row | `data/live_shows_current.tsv` → `staging` |
| 2 | Add a `Sell` row for the ticket | `data/live_shows_potential.tsv` → `staging` |
| 3 | Add a dated line to the row's Private Notes (listed, where, asking price); keep the row | `dan2bit/live-shows-private → current_private.tsv` |
| 4 | Delete the show event from the Dan Concert Calendar, if one exists | Google Calendar |
| 5 | Verify | see below |

**Rules:**

- **Remove first, then add; both writes in the same commit when committing from a
  clone.** The Sell row's `Artist` must not be the bare artist string of an
  `upcoming` current row — the reconciler matches on exact Artist + first ISO date
  and would take it for a purchase signal and delete it. The existing paper-ticket
  rows carry `<Artist> (paper ticket)`; follow that. Removing the current row first
  also means the show is never in both lists.
- Build the Sell row from a field-array per the sentinel rule in the potentials
  protocol below: `Decision` = `Sell`, `Watching For` = the ticket count, `Tier` =
  `-`, `Ticket Service` = how the ticket was bought, `Purchase URL` = the resale
  listing (the one place a Sell row may carry a reseller link) or `-`, `Event URL` =
  the venue's own page, `Face Price` / `Fees Notes` = the asking price and terms,
  Prev/Next brackets = `-`. Sort Buy → Choose → Sell → Pass.
- `Notes` stays facts and reasons only, never status (#440): say how a buyer reaches
  Dan, not that the ticket "was moved" or "is still available".
- The private sidecar row is the cost basis for the eventual sale (Routine 6 Steps 3
  and 4), so it is kept, not deleted. `spending.tsv` is untouched until the ticket
  actually sells.
- If the listing is withdrawn and Dan is going after all, reverse it: delete the Sell
  row and re-append the `upcoming` row (the Routine 1 append, reusing the kept sidecar
  row — its `in-page purchase` marker makes Routine 1 verify rather than duplicate).
- **Verify:** run `scripts/validate_current.py`, `scripts/validate_potential.py` and
  `scripts/check_brackets.py`, then grep both files for the show date: it must appear
  in the Sell row and in no `upcoming` row for that artist.

---

## `live_shows_potential.tsv` write protocol

**19 columns — no exceptions.** `validate_potential.py` enforces this, along with the
`Decision` vocabulary, the date format, the bracket columns and the sort order. Write
every column even when its value is empty. Omitting a single empty field mid-row shifts
everything to its right by one position and the row is then padded back to 19, so the
field count still looks correct — that is exactly how eight rows were silently corrupted
from `Fees Notes` rightward, with the Notes paragraph rendering inside the Next Show
bracket. MCP trailing-tab stripping produces the same class of damage from the other end.

**SENTINEL RULE, escalated to a hard constraint (2026-09-22, superseding the
2026-09-16 note below): every empty/unknown cell in this file is a literal `-`
character, never a bare blank — no exceptions, no boolean-flag columns exist
in this schema to exempt.** There is no semantic distinction between "blank"
and "dash" anywhere in this file; both mean "unknown," so `-` is simply the
mandatory rendering of that state. "Write every column even when its value is
empty" is about *count* — 19 tab-separated fields, always — but it is equally
about *content*: a bare empty cell between two tabs is not an acceptable way
to satisfy that count, even though it passes the field-count check exactly as
well as `-` does. This is not a style preference: `create_or_update_file` has
a proven defect that silently drops a tab in a run of consecutive blank
fields (root-caused 2026-09-22, see the validation-trust rule above), and a
visible `-` is what makes such a drop show up in an ordinary diff or read
instead of vanishing into indistinguishable whitespace. `TBD` remains a
distinct, non-interchangeable value from `-`:
- `TBD` — the value is known to exist but hasn't been looked up yet (a price before
  on-sale, fees not yet checked at checkout).
- `-` — there is no value to fill in at all (no ticket service, no purchase URL, no
  event URL yet, because the show was just announced with no on-sale details).

Build a new or edited row from a positional field-array (header-name-indexed
dict → `'\t'.join()`), setting every field explicitly with `'-'` as the
default for any field not otherwise populated — never rely on a dict omission
defaulting to `''`. Hand-splicing or pasting row text into existing TSV
content is banned for this reason: it is exactly how a run of blank fields
gets typed in the first place, and exactly what produced two separate silent
tab-loss corruptions on this file in one session (2026-09-22) before the full
repo-wide backfill to `-` closed the gap. History below, preserved for
context: two Choose/Pass rows added 2026-09-16 (Kenny Wayne Shepherd, The
James Hunter Six — both "just announced, not yet on sale") left Ticket Service /
Purchase URL / Event URL as three consecutive truly-empty cells; `validate_potential.py`
column count was fine at 19, but both rows needed a same-day follow-up commit once
flagged. The pattern to copy is any existing "just announced" row, e.g. Beck:
`Live Nation / Ticketmaster\t-\t-\tTBD` — service name filled in, both URLs `-`,
price `TBD`.

**Buy and Choose rows need both links (2026-10-27).** Any writer - an inbox routine,
a chat request, research, a Choose upgrade from Pass - proposing or upgrading a Buy or
Choose row first works the `EMAIL_WORKFLOWS.md` -> **Event URL Rule** lookup order,
starting from the venue's `Event URL Pattern` / `Purchase URL Pattern` columns in
`data/venues.tsv`. The confirmation shows both URLs with their source; a link that
can't be found is asked of Dan before the write. Fallbacks once he has answered:
`Event URL` = the venue's `Venue Event Calendar` URL, `Purchase URL` = `-`. Resellers
and listing aggregators (StubHub, SeatGeek, JamBase, Songkick, Bandsintown and the
like) are never written to either column of a Buy or Choose row.

**Run `python3 scripts/validate_potential.py` before committing, not after.** It reads
the file raw and never pads short rows, which is the point: a reader that tops a row up
to the header width cannot see the defect it exists to catch.

**Dates carry a weekday, and it must agree.** `2026-10-22 Thu` is checked against the
calendar. A multi-night run is written as a range (`2026-09-25 Fri - 2026-09-27 Sun`)
and only the leading date is validated.

**Always fetch a fresh SHA immediately before writing.**

The sequence for every write:

1. `get_file_contents` → capture current `sha` and content
2. Apply the change (add row, remove row, or field update)
3. Re-sort the full file: `Buy` → `Choose` → `Sell` → `Pass`, date ascending within each group
4. Run `python3 scripts/validate_potential.py` — fix anything it reports before step 5
5. Commit to `staging` via `create_or_update_file` with the freshly fetched `sha`

### Pass reason tags

On a Pass row the `Watching For` cell is not a watch. It records why the show was ruled
out, as tags from a closed vocabulary that the site reads to show the reason at a glance:

| Tag | Meaning |
|---|---|
| `block` | The date falls in a calendar block. |
| `distance` | The venue is too far for this act. |
| `density` | An adjacent night, or the same night, is already taken by a held show. |
| `repeat` | Seen or signed already with no show-goals target left, a repeat too soon after the last show, or another date on the same tour was chosen. |

- Write `-` when none applies (a taste call, a bill that does not fit, "passed at listing").
- Several tags are separated by single spaces, each at most once, always in the order
  `block distance density repeat` - for example `block repeat`.
- No prose in this cell on a Pass row. A condition that would reopen the row ("only if
  the date is confirmed", "if a closer venue is added") goes in `Notes`.
- `block` is the whole public record of a calendar-block conflict. The conflict-wording
  rule in `EMAIL_WORKFLOWS.md` still holds: never a block's dates or reason.
- When a row moves into Pass, replace whatever the cell held with tags or `-`. When a
  Pass row is restored to Choose or Buy, reset the cell to `-` and write a real watch
  if there is one. The in-page decision control does both resets on its own.
- `validate_potential.py` (check 7) rejects anything else, and `auto-promote` runs it,
  so a Pass row with prose in this cell blocks promotion to `main`.

**Private notes for a potential** (purchasing reminders, fee-avoidance, promo codes,
box-office tips) go to `dan2bit/live-shows-private → potential_private.tsv`, keyed by
`Artist` + `Date` — not a column in the public file (removed in PR #59).

**Notes records facts and reasons, never status (#440).** The `Decision` column is
the only place a row's status lives. Decisions change on the web - the in-page editor,
or off-site while buying a ticket - and nobody edits `Notes` when they do, so any prose
that says what the decision is or was contradicts the row the moment it changes, and
nothing re-validates it. `Notes` and `Availability Notes` carry:
- OK: why the show does or does not fit (genre, tier, distance, density, calendar
  block, venue preference), who is on the bill, how it surfaced, and what other show
  it collides with - named by **artist, venue and date**, so the reader looks up that
  row's state rather than trusting a copy of it.
- Not OK: the row's own decision or any change to it (`upgraded to`, `added as
  Choose`, `Pass per Dan`, `left as Choose`, `once purchased`), and the decision or
  purchase state of other rows (`see Choose entry above`, `already purchased`,
  `(Pass)`).
- "Same band as the Oct 9 Hamilton Live show" survives a decision change. "Pass per
  Dan, already purchased the Oct 9 show" does not.

`scripts/check_potential_status_notes.py` scans both prose columns for status wording
(advisory, exit 0; findings in the data-hygiene job summary) and reports a cited
decision that disagrees with the referenced row's actual `Decision` as its own section.
It is a text heuristic with false positives, which is why it warns rather than blocks -
the same split as `check_name_drift.py` (#220).

**Prev/Next Show bracket rule:** Brackets are only calculated for Buy and Choose rows.
Sell and Pass rows always have empty (`-`) Prev/Next columns. Brackets represent the
surrounding purchased upcoming shows to help evaluate density.

- When a Buy or Choose row is downgraded to Pass or Sell, clear its brackets at the same time.
- Bracket recompute **after a purchase** is owned by the CI reconciler
  (`scripts/reconcile_purchases.py`, #152) — do not hand-recompute; verify. When
  brackets are edited by hand for any other reason, only update Buy and Choose rows —
  never populate brackets on Pass or Sell rows.
- "2 shows in 2 nights is a no-go for lower tiers" — factor into bracket review.

**Never reintroduce `#` comment blocks** into `live_shows_potential.tsv` (or any
in-page-editable TSV). The in-page editor derives the header from `raw.split('\n')[0]`;
a comment block wipes all rows on save (issue #80). `validate_potential.py` fails on any
`#` line, and reports it before the header check so the diagnosis is not buried under a
confusing one-column-header error.

**A note for anyone extending this schema.** A column shift is only detectable where a
strongly-typed column sits downstream of where the shift begins. Everything from
`Fees Notes` to `Box Office` is free prose, which is why that corruption ran silently to
the end of the row — the bracket-column format rule exists largely to plant a typed
column at index 14/15. Appending more free-text columns widens the blind spot.

---

## `artists.tsv` counting policy

**Times Seen counts every appearance** — headliner and supporting act alike.

**New Entry Rule — support acts:** A supporting artist not yet in `artists.tsv` gets a
new row added **only when their second appearance is recorded.** One-off openers do not
get entries.

**Exception — hat signers (2026-11-10):** a support act gets its row at its **first**
appearance when the hat is signed by the act itself or by a member of it. The row goes to
the billed act: the signer's own name for a solo opener, the band for a member of a support
band (Aila Wildman -> `The Wildmans`). A touring player in someone else's backing band (e.g.
Laura Chavez with Vanessa Collier, Pops Magalhães with Artur Menezes) never gets a row of
their own; the bill's act is the only candidate. Book signatures do **not** trigger this
exception. Fill the row like any other: counts from the builder (`audit_times_seen.py` must
stay green), Spotify URL, YouTube handle, Bandcamp URL per *Bandcamp URL upkeep*, and a
`hat_eligibility.tsv` row per the hat protocol below.

**First Seen / Most Recent Seen** use the same inclusive logic across all roles.

**History files are the source of truth.** Audit `history/*.tsv` and
`live_shows_current.tsv` together when in doubt.

Commits to `staging` in `dan2bit/live-shows`.

### Component artist / bill provenance (issue #103)

A combined bill (co-headliner pairing or supergroup name) creates a sighting for
**each component artist**, not just the bill name — but only when a component artist
would plausibly headline their own show. The test: **would this name plausibly headline
independently?** Taj Mahal, Keb' Mo', Joe Satriani, and Steve Vai all clearly would (and
several already have). A touring bassist or keyboardist would not.

**Artists that pass the test** get their own `artists.tsv` row, with:
- `Times Seen` / `First Seen` / `Most Recent Seen` computed from the bill's show row,
  same as any other sighting
- `Via` column set to the bill name (e.g. `SatchVai Band`, `TajMo: The Taj Mahal & Keb' Mo' Band`)

The bill name itself **keeps its own row too**. Both rows carry the count for the same
night — this mirrors how a headliner and a supporting act both get credited for one
show already; it is not a bug to reconcile.

**Artists that fail the test** (band members, sit-ins, sidemen — e.g. Laura Chavez,
Scot Sutherland, DeShawn Alexander) stay in `data/seen_with.tsv` only. No `artists.tsv`
row, no `Via` entry.

**`Via` is informational, not load-bearing.** It records provenance for a component row
so it's clear the sighting came via a bill rather than the artist's own headline show.
It does not gate or discount the count.

### Promotion from `seen_with.tsv` (conversational only)

If a `seen_with`-only artist later headlines or co-headlines independently — e.g. Laura
Chavez eventually plays a solo show — that is the trigger for a **one-time backfill**:
their prior `seen_with` appearances fold into the new `artists.tsv` row, with `Times Seen`
/ `First Seen` computed from those prior appearances plus the new one, and each prior
appearance still traceable via `Via`.

**This trigger is conversational, never scheduled.** There is no periodic scan of
`seen_with.tsv` for promotion candidates. The backfill happens naturally when processing
a ticket purchase (Routine 1) or post-show notes (Routine 2) for an artist who already
has `seen_with` history — check `seen_with.tsv` for the artist name at that point, and
if found, fold the prior appearances in as part of creating the new row.

---

## `fast_track.tsv` protocol

**`fast_track.tsv`** is a curated list of artists who should be treated as immediate
buys when a local show surfaces — skipping the potential list evaluation cycle entirely.

**Discipline:** Fast Track is strictly for artists who would NOT already be caught as
a strong buy based on show history. Artists with an established DC attendance history
must NOT be added here.

When a Fast Track artist's ticket is purchased, the public `data/fast_track.tsv` row
is removed by the CI reconciler (#152, exact Artist match) — verify, don't re-remove.
The private `dan2bit/live-shows-private → fast_track_caps.tsv` twin is deleted by the
in-page purchase modal (step 4) or, for email-only purchases, by Routine 1 Step 7 —
line-preserving, keeping the leading `#` comment block intact.

**Never reintroduce `#` comment blocks** into `fast_track.tsv` — same in-page-editor
hazard as potentials (issue #80).

### Adding a row (every time, no exceptions)

A fast-track row is a pre-authorised buy, so the point is to hear about the DMV
date before the presale closes. The row alone does not do that; the watcher does.

1. Append the `fast_track.tsv` row (public, `staging`), with the artist's own Tour URL.
2. Append the private `dan2bit/live-shows-private → fast_track_caps.tsv` twin.
3. Follow on BIT and Seated (the `follows-watch` mail will remind; Songkick is frozen).
4. **Add a `tools/watch/watches.tsv` row for the tour page, `kind artist`,
   `check_every_days 1`** - every fast-track artist is on the daily cadence (set
   2026-10-03), because a week's lag can be the whole presale window. Use the
   `watch-manager` skill, which starts with the plain-fetch test. Which URL to watch
   depends on how the page is built, and the page itself is often the wrong answer:

   | what the Tour URL turns out to be | watch this instead |
   |---|---|
   | server-rendered list (WordPress, Bandzoogle, a plain theme) | the page |
   | Seated widget (`widget.seated.com/app.js`, `data-artist-id` in the embed) | `https://cdn.seated.com/api/tour/<data-artist-id>?include=tour-events` - the artist id is the tour uuid (Miko Marks, Danielle Ponder) |
   | Bandsintown widget, or Squarespace's built-in Tour Dates block (`sqs-block-tourdates`) | `https://rest.bandsintown.com/artists/<id_NNN or URL-encoded name>/events?app_id=js_<site domain>` - BIT's public endpoint, no session (Sugaray Rayford, Grace Bowers, Garret T. Willie) |
   | nothing in the HTML and no recognisable widget | not watchable headless; say so, and leave it on the interactive Chrome pass |

   A watched tour page that mails is a fast-track buy signal; the cap check is still
   the human's, per "When Fast Track applies" below.
5. When the row is retired (ticket bought, reconciler removes it), set the watch row's
   `active` to `N` rather than deleting it - the snapshot is cheap and the next DMV
   date is still worth hearing about.

### Cap defaults

| Cap | Default | Narrower options |
|-----|---------|-----------------|
| Price Cap | $100 all-in | Any lower dollar amount |
| Distance Cap | Regional (DC/MD/VA + Baltimore, ~60 mi) | Local (DC/MD/VA only) / Extended (~90 mi) |
| Venue Cap | Mid (small rooms + 9:30 Club, Wolf Trap Barns, State Theatre, ~500–1200 cap) | Small (Birchmere/Hamilton/Rams Head/Hub City tier only) / Large (adds Wolf Trap Filene, The Anthem) |

If **any cap is exceeded** — surface as a **Choose** recommendation in
`live_shows_potential.tsv` instead, noting which cap was exceeded.

### When Fast Track applies

During Routine 3 (Step 2) and Routine 5 (Step 4):

1. Look up the artist in `fast_track.tsv`
2. Check all three caps against the show details
3. **All caps satisfied** → present as **Fast Track buy**. No potential list row needed.
4. **Any cap exceeded** → present as Choose recommendation, flagging which cap was exceeded

---

## `data/show_goals/hat_eligibility.tsv` protocol

Single source of truth for hat-signing eligibility (#115). Schema: `Artist | Hat Eligible | Basis`.
- **Semantics:** `Yes` = female artist or female front/co-lead. Band-member / backing-singer
  cases are `No` until a signature is actually obtained, then flipped with a membership
  `Basis` (materialized exception). `Basis` records membership/fronting facts only —
  never signature assertions; completion is sourced exclusively from `hat_signatures.tsv`.
- **The flip applies only to `of <band>` signers.** The materialized exception exists because
  an `of <band>` signature credits the band, so the band's `Yes` resolves to `completed`. A
  touring player in a male bandleader's eponymous band signs as `w/ <leader>`, which credits
  the signer only, so the act stays **`No`** (e.g. `Artur Menezes | No | male bandleader; his
  touring band members are credited individually (w/), not the act`). Flipping such an act to
  `Yes` would show a permanent open `not_yet` target for a signature that already happened.
  Keep the `No` row rather than deleting it: an absent row triggers a fresh eligibility
  lookup in Routines 1 and 2.
- **Writes:** `staging`, full-file pushes, fresh blob SHA before every write. Not
  in-page-editable; keep it comment-free anyway.
- **Upkeep:** every new artist row in `artists.tsv` / `fast_track.tsv` / `follows_master.tsv`,
  and every new show row (headliner or named support) in `live_shows_current.tsv`, gets
  an eligibility row for any artist not already present in the same session.
- Forkers: the file is goal-specific and safe to delete — the builder emits
  `hat_eligible: null` when it is absent (graceful degradation per #115).

## `spending.tsv` write protocol

`dan2bit/live-shows-private → spending.tsv` is the **sole long-term authority** for
spending data. The per-show cost breakdown also lives in `current_private.tsv` (a
purchase-time snapshot), but that is not the authority.

**Always fetch `spending.tsv` fresh from the private repo immediately before appending.**
Do not rely on a locally cached copy — it may have been updated since pre-flight.

Append one row per show:

```
Show Date | Artist | Ticket Cost | Food & Bev | Parking | Merch | Artist Interaction | Show Total | Notes
```

This step is **mandatory even if all spending amounts are zero**. A missing row cannot
be reconstructed from the activity log alone. If the write fails for any reason:
present the full row data in conversation before closing the routine, flag it in the
activity log draft, and correct it before closing.

Commits to **`main`** in `dan2bit/live-shows-private`.

---

## `tools/watch/watches.tsv` write protocol

Registry for the daily page-watch system (replaces the retired changedetection.io
pod — full design in `docs/AGENTIC_WORKFLOWS.md` → page-watch system design note).
Schema: `slug | name | url | kind | check_every_days | last_checked |
ignore_contains | extractor | active | notes` — 10 columns, `-` sentinel for a
genuinely-empty cell (same convention as potentials, above).

**No browser, no Playwright, ever, for anything in this registry — a hard
constraint, not a per-site judgment call.** A candidate URL is added only after
a plain HTTP fetch confirms it renders real content headless. A page that needs
a live browser session to show anything real stays off this registry entirely
and stays on the existing monthly interactive-Chrome pass instead — this is the
lesson the prior pod's retirement exists to encode, not a preference to
re-litigate per site. See the `watch-manager` skill
(`tools/playbooks/skills/watch-manager/SKILL.md`) for the required test-fetch-first
procedure.

**Confirmation gate, always.** Every write here — a new row, a retirement, a
cadence change — goes through explicit Dan confirmation first, same as any other
data write in this repo. Adds and retires normally originate from the
`watch-manager` skill's conversational flow, not from Routine 9 (which only
reads the mail this system produces) or any other inbox routine.

**`last_checked` and the snapshot files under `tools/watch/snapshots/` are
CI-owned state.** `daily-page-watch.yml` (via `tools/watch/watch_diff.py`)
updates `last_checked` and the matching snapshot (`<slug>.txt` for `kind=artist`,
`<slug>.json` for `kind=venue`) as part of its normal daily run — a session doing
conversational add/retire work touches the registry row itself, and seeds a
fresh baseline snapshot when adding a new row, but should not hand-edit
`last_checked` or an existing snapshot on an active row; that state belongs to
the daily job.

**Never fabricate a baseline snapshot when adding a new watch.** Leave
`tools/watch/snapshots/` alone for that slug and let the first real CI run seed
it from a genuine live fetch, which also correctly sends no mail for that first
run (nothing to diff against yet). A hand-written guess at "what the page
currently looks like" risks the very next real run reporting invented changes
that are really just the guess being wrong.

Commits to **`staging`** in `dan2bit/live-shows` — public-repo, non-sensitive
data (a URL and a check cadence, no cost or personal information), the same
tier as `fast_track.tsv`.

Related: conversational add/retire/force-check procedure —
`tools/playbooks/skills/watch-manager/SKILL.md`. Inbox handling of the mail this
system produces — `EMAIL_WORKFLOWS.md` → Routine 9.

---

## `artist_modal_index.json` — frozen schema (issue #107)

Build-time precomputed payload for the artist modal / `#artist/{slug}` route. **Public**,
name-keyed, lazy-loaded on first open. Path: `data/artist_modal_index.json`. Rebuilt by CI
(`artist-modal-index.yml`, mirrors `recommend-index.yml`) on any change to a payload/score
source; commits to `staging`. The affinity score is a pure function of **public** data, so
the whole index is public-safe; the only personal signal (⭐ favorite, #116) is never baked
here — it merges client-side from the private repo when authed.

### Top level
Name-keyed dict (key = the normalized CANONICAL name of the artist's identity, as
resolved by `ArtistResolver` in `scripts/name_forms.py` from `recommend_aliases.tsv`,
`artist_relations.tsv` and the derived defaults):

```jsonc
{
  "schema_version": 1,
  "generated_at": "2026-07-02T20:00:00Z",
  "artists": { "vanessa collier": { /* per-artist object */ } },
  "aliases": { "trombone shorty": "trombone shorty orleans avenue" }   // additive (#199-era; see below)
}
```

**`aliases` (additive top-level key):** `{norm-space alias → canonical artist key}`,
emitted by `build_artist_index.py` from `recommend_aliases.tsv` plus every attested
spelling the resolver folds into another identity, and consumed by `openArtistModal`'s
fallback in `artist-modal.js`, so alias-form names (bare "Trombone Shorty", "X and Y"
billings) resolve to the canonical record. `openArtistBySlug` reads the same map for a
slug it does not know (hyphens read as spaces), so the slug of a record that was merged
into another identity (`#artist/ally-venable-band`) still opens the surviving record.
Three facts worth knowing:
- **Additive only** — the `artists` contract is unchanged. A fork regenerating the
  index gets the key automatically; an index without it degrades gracefully (the
  client fallback is null-guarded).
- A billing variant that renders "No details on file yet." in the modal is fixed
  with a `recommend_aliases.tsv` row, **not code**.
- The same alias file drives three consumers: the recommend index, this artist
  index, and the show-row match in `close_photo_issue.py` — one data file, three
  joins.

### Per-artist object (source · null-rule per field)

```jsonc
{
  "name": "Vanessa Collier",            // display name
  "slug": "vanessa-collier",            // route + cross-link key
  "spotify_id": "5WLpN9bFV4liSYhf4J3aVs",
  "mbid": "…",                          // artist_spotify.json lastfm.mbid; null if absent

  // Identity
  "image_url": "https://i.scdn.co/…",   // BUILD-TIME resolved: Spotify Web API images[] -> embed og:image -> null
  "banner_url": null,                   // P2 (TheAudioDB/fanart.tv by mbid); null in P1
  "genres": ["blues","soul"],           // lastfm.tags (top N); [] if none
  "listener": {"tranche":"popular","raw":471203},  // lastfm.listeners + config; null if no listener data

  // Taste tier (dots + affinity input)
  "tier": {"label":"Strong","rank":4},  // follows_master Tier; rank 1-4 (Lower->Strong).
                                        //   Legacy / not-in-follows -> rank:null (no dots, excluded from affinity)

  // History — CANONICAL from ledger, NOT artists.tsv "Times Seen" (drifts after history repairs, cf #103)
  "seen": {
    "count": 7,                         // deduped rows across history/*.tsv + seen_with.tsv
    "first": "2023-10-14",
    "recent": "2026-05-03",
    "show_log": [                       // BAKED (bounded ~1-7 rows/artist; self-contained modal)
      {"date":"2026-05-03","venue":"The Hamilton","via":null,"photo_url":"https://…","role":"headliner"},
      {"date":"2024-…","venue":"…","via":"SatchVai Band","photo_url":null,"role":"principal"}  // via = headliner for seen_with
    ]
    // role (additive): headliner | support | principal | guest | seen_with | via.
    // principal and guest come from data/bill_annotations.tsv and outrank the ledger's
    // own reading of the same date (a co-bill principal the ledger lists as support
    // shows as principal). via = credited through the artists.tsv Via column.
  },
  "fast_track": false,                  // fast_track.tsv membership (affinity floor + "1st" framing)

  // Affinity gauge — build-time derived (see formula below)
  "affinity": {"score":0.976,"band":"high"},  // null when render-gate fails (no hat). Never 1.0 (⭐ pins client-side).

  // Badges
  "badges": {
    "hat": "completed",                 // completed|not_yet|absent — hat_eligibility.tsv(#115)+hat_signatures.tsv (canonical); not_yet suppressed while hat_eligible null
    "book": "completed",                // autograph_books_eligibility.tsv (In APS/RHBS + page) + book_signatures.tsv (completion via attribution)
    "book_detail": {"aps":{"in":true,"signed":true,"page":"42"},"rhbs":{"in":false,"signed":false}},
    "vip": 2,                           // artists.tsv VIP Count (non-numeric -> 0)
    "photo": 3                          // count of non-null show_log[].photo_url; badge when >0. (-> Google Photos link deferred: #117)
  },

  // Music
  "latest_release": {                   // null if none
    "name":"Do It My Own Way","type":"album","date":"2025-…",
    "url":"https://open.spotify.com/album/…",
    "image_url":"https://i.scdn.co/…"   // BUILD-TIME resolved (same chain as identity)
  },

  // Similar (resolved)
  "similar": [                          // lastfm.similar
    {"name":"Southern Avenue","in_tracker":true,"slug":"southern-avenue"},  // -> cross-link modal
    {"name":"Nikki Hill","in_tracker":false,"slug":null}                     // -> client builds Last.fm link
  ],

  // Links footer (constructed/resolved at build; null when unavailable)
  "links": {
    "spotify":"…","youtube":"…","lastfm":"…",
    "musicbrainz":"https://musicbrainz.org/artist/{mbid}",
    "bandsintown":"…","seated":null,
    "setlistfm":"https://www.setlist.fm/search?query=…"   // search link (decision 4)
  }
}
```

### NOT in the index (row-local — joined client-side from loaded arrays)
Upcoming **countdown**, the **"Considering {date} · {venue} · {decision}"** line, and the
**venue drive-time chip** come from the already-loaded `live_shows_current` /
`live_shows_potential` arrays at render time — never baked (so they never go stale).

### Client-side overlays (not baked)
- **⭐ favorite (#116, P2):** merges only when authed; overrides `affinity.score -> 1.0`
  and adds the star marker. Private repo; never in this public index.
- **`features.spotify: false`:** hides the music/lastfm sections; the fields still ship.

### Affinity formula (config: `config.yaml -> badges.affinity`)
```
T    = Strong 1.0 · Medium-Strong 0.7 · Medium 0.45 · Lower 0.2 · (Legacy|not-in-follows) -> null->0
S    = 1 - exp(-seen/2.5)                    # seen from history + seen_with; asymptotic (S(1)=0.33, S(7)=0.94)
Seff = max(S, fast_track ? 0.33 : 0)         # fast-track floors at "seen once"
G    = goals = 0.6·hat_signed + 0.4·book_signed   # goals composite (config: goals_split); extensible per #85
score = clamp(0.35·T + 0.40·Seff + 0.25·G, 0, 1)   # asymptotic; NEVER 1.0 without the ⭐
render the hat iff (T!=null OR seen>0 OR any signing OR fast_track)
band  = high >=0.60 · medium >=0.30 · low <0.30      # frozen; also in config
```

### Badge state rules
- **hat:** absent if not `hat_eligible` (#115) · completed if any canonical signer in
  `data/show_goals/hat_signatures.tsv` maps to the artist per the attribution vocabulary
  in `docs/GOALS_SPEC.md` § Source binding syntax (`self`, `of <band>`, `<name> entry`
  credit; `w/ <band>` and `co-bill w/ <band>` don't) · else not_yet. Completed always
  wins regardless of eligibility. `hat_eligible` is null only for artists outside
  `data/show_goals/hat_eligibility.tsv`; while null, render completed-vs-absent only.
- **book:** absent if `In APS`!=Yes AND `In RHBS`!=Yes (per
  `data/show_goals/autograph_books_eligibility.tsv`) · completed if any row in
  `data/show_goals/book_signatures.tsv` maps to the artist per the attribution
  vocabulary (same rules as hat) · else not_yet. `book_detail` (`{aps: {in, signed, page},
  rhbs: {in, signed}}`) is derived from the same two files: `in`/`page` from
  eligibility, `signed` per-book from the event log.
- **photo:** count of non-null `show_log[].photo_url`; badge when >0 (-> link: #117).

### Builder inputs (all public -> index is public-safe)
`history/*.tsv` + `seen_with.tsv` (seen) · `follows_master.tsv` (tier) · `fast_track.tsv`
(floor) · `artists.tsv` (photo/Spotify, VIP) · `data/show_goals/hat_eligibility.tsv`
(hat eligibility, #115) · `data/show_goals/hat_signatures.tsv` (hat completion, canonical) ·
`data/show_goals/autograph_books_eligibility.tsv` (book eligibility + page) ·
`data/show_goals/book_signatures.tsv` (book completion, canonical) ·
`artist_spotify.json` (image_url, latest_release,
lastfm, similar) · `config.yaml` (weights, tranches) · `recommend_aliases.tsv` (normalize).

Related: #107 (parent) · #115 (`hat_eligible`) · #116 (⭐ favorite) · #117 (photo link).
