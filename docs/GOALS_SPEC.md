# GOALS_SPEC.md

Frozen design for the show-goals system — the contract that the goal data files
under `data/show_goals/`, the index builder (`scripts/build_artist_index.py`),
and the site's badge rendering implement against. All rollout stages have
landed; see [Implementation history](#implementation-history).

The issue numbers, ratification dates, and decision records behind this spec
are logged in [`ISSUE_LOG.md`](ISSUE_LOG.md) (Show-goals system section).

---

## Overview

A **goal** is a tracked accomplishment (hat signed, book signed, photo taken, video
captured) that binds to existing data sources rather than a dedicated per-row column.
Goals produce badges on show rows and in the artist modal, and contribute to the
affinity score.

The design principle is **source-binding + universal-null degradation**: each goal
declares where its accomplishment data lives; missing data (absent file, empty config,
uncurated artist) degrades gracefully to `absent` without new builder semantics.

Deleting `data/show_goals/` entirely, or emptying the `show_goals` config list,
produces a badge-free but fully functional site. This is the system's
[exit criterion](#exit-criterion).

---

## Config shape

Goals are declared in `config.yaml` as a list under `show_goals`:

```yaml
show_goals:
  - key: hat
    label: HAT
    icon: "🎩"
    color: "#e8a838"
    source: event_log:hat_signatures
    eligibility: hat_eligibility
  - key: book
    label: BOOK
    icon: "📚"
    color: "#8b6b4a"
    source: event_log:book_signatures
    eligibility: autograph_books_eligibility
  - key: photo
    label: PHOTO
    icon: "📷"
    color: "#5aa1e5"
    source: column:Photo URL
  - key: video
    label: VIDEO
    icon: "🎬"
    color: "#c85555"
    source: column:Playlist URL
```

Fields per entry:

| Field | Required | Description |
|---|---|---|
| `key` | yes | Stable identifier used in badges and index (`hat`, `book`, `photo`, …) |
| `label` | yes | Short display string for the badge |
| `icon` | yes | Emoji string (no icon-path system) |
| `color` | yes | Badge base color as CSS hex |
| `color_dim` | no | Explicit override for the CSS `--<key>-dim` variable. If omitted, derived from `color` via HSL darkening. |
| `color_bg` | no | Explicit override for the CSS `--<key>-bg` variable. If omitted, derived from `color` via HSL darkening. |
| `source` | yes | Binding rule; see [Source binding syntax](#source-binding-syntax) |
| `eligibility` | no | Eligibility file name (without extension) under `data/show_goals/` |
| `weight` | no | **Obsolete** — ignored (builder warns). Affinity contribution is now uniform per completion event; see [Affinity contribution](#affinity-contribution) |

The four goals above are the initial set. A fork may add, remove, or edit any
entry without code changes.

---

## Source binding syntax

Four binding types, all string-form for YAML readability. A goal has exactly one
binding — no merging of multiple sources per goal.

### `event_log:<name>`

Resolves to `data/show_goals/<name>.tsv`. Base schema (the hat pattern):

```
seq | signer | attribution | show_date | venue | region | photo_ref | legible | confidence | notes
```

`book_signatures` inserts a `book` column between `attribution` and `show_date`
(indicating which book was signed, e.g. `APS` or `RHBS`).

**Attribution vocabulary** — the string in the `attribution` column determines how a
signature maps to artists. The signer is always credited; the attribution controls
whether a *second* artist is also credited:

| Attribution | Maps to | Meaning |
|---|---|---|
| empty or `self` | signer only | signer signed on their own behalf |
| `of <band>` | signer AND `<band>` | signer is a member of the band |
| `<name> entry` | signer AND `<name>` | book prints the artist under a different name (alias case) |
| `w/ <band>` | signer only | signer signed at the band's show (guest / opener / touring) |
| `co-bill w/ <band>` | signer only | signer signed at a co-billed event |
| any other freeform text | signer only | (default) |

Rationale for the `of` vs `w/` split: `of <band>` means the signer *is* the band
(a member); crediting the band reflects that "the band was signed" via one of its
people. `w/ <band>` means the signer merely signed *at* the band's show — the band
did not sign anything, so it does not receive completion credit.

Example: signer=`Kanene Pipkin`, attribution=`of The Lone Bellow` maps to both
`Kanene Pipkin` and `The Lone Bellow` — either would render the badge as completed.
By contrast, signer=`Rebecca Porter`, attribution=`w/ John Hiatt` maps only to
`Rebecca Porter` — John Hiatt did not sign, his opener did.

**Amendment note (during builder implementation):** the originally ratified
version of this table treated `of` and `w/` identically, both crediting signer
AND band. That specification also disagreed with the pre-existing hat
implementation, which credited only the band for `of <band>` (dropping the
signer). Both were bugs — the vocabulary above is the corrected form, and the
builder implements it uniformly for both hat and book event logs.

### `column:<name>`

Non-empty check on a named column of the show row. Empty string, `-`, and `None`
all count as absent; any other value counts as present.

### `interaction:<value>[|<value>...]`

Matches when the `Artist Interaction` field equals any of the listed values.
E.g. `interaction:Photo|Both`. This binding demotes Artist Interaction from a
parallel encoding to storage that goals bind to.

### `plan:<name>`

Resolves to `data/show_goals/<name>.tsv`, a list of things approved for one specific show:

```
show_date | artist | item_id | notes
```

`artist` is the act on the bill the badge hangs on, joined to the row with the same bill-key
rules as the other goals. There is no eligibility: the badge appears only on a show a row
names. The goal's optional `signatures` field names a signature log carrying `item_id` and
`show_date`; a plan row is completed when that log has the same item signed on the same night.

The one goal of this kind is `item`, bound to `plan:bring` with
`signatures: item_signatures`: an unsigned item from the items ledger approved to bring to
an upcoming show. `python3 tools/items/ledger.py bring --show DATE --approve ITEM` writes the
row, and `ledger.py check` validates the file.

A `plan:` goal renders row badges only. It contributes nothing to the affinity G-term and is
not baked into the artist index: a signed item already earns the purchase bonus.

---

## Eligibility file (optional per goal)

An eligibility file lives at `data/show_goals/<name>.tsv` (name from the `eligibility`
config field). Schema:

```
Artist | Eligible | Basis
```

The second column header is **`Eligible`** (uniform across goals) — not `Hat Eligible`.

**Semantics** vary by goal, but the mechanics are shared:

- **Curated eligibility** (hat): `Yes` = "would I try to get this signed?" — hand-curated intent.
- **Factual eligibility** (book): `Yes` = "is this artist printed in the book?" — book-entry keyed.
  Book files carry additional columns alongside `Eligible` (per-book `In APS`, `APS Page`, `In RHBS`).
- **Event-log-only goals** (picks, paper setlists): no eligibility file. Universal-null degradation
  applies — the builder emits `eligible: null`, which renders completed-vs-absent only.

Absent-file and universal-null are the same code path (the builder's existing
degradation); no new semantics are introduced.

---

## State rules

Three states per goal: **`completed`**, **`planned`**, **`absent`**. Computed on the fly,
never stored. `completed` always wins over eligibility.

### Row-level (a specific show row × goal)

Rendered as the row's badge in the show tables (`app.js` `buildBadges`).

| Source type | `completed` | `planned` | `absent` |
|---|---|---|---|
| `event_log` | any signature's `show_date` matches AND attribution maps to the row's artist | `Eligible=Yes` AND row is upcoming AND not completed | otherwise |
| `column` | column non-empty and not `-` | row is upcoming AND not completed | otherwise |
| `interaction` | AI field matches any configured value | row is upcoming AND not completed | otherwise |
| `plan` | a plan row names this show and artist AND its item has a signature dated that night | a plan row names this show and artist AND row is upcoming AND not completed | otherwise |

### Artist-level (modal / affinity)

Rendered as the modal badge and fed into the affinity G-term.

| Source type | `completed` | `planned` | `absent` |
|---|---|---|---|
| `event_log` | any signature row maps to this artist (attribution rule) | `Eligible=Yes` AND not completed | otherwise |
| `column` | any of this artist's rows satisfies the check | — (column sources don't project artist-level intent) | otherwise |
| `interaction` | any of this artist's rows matches | — | otherwise |

Note: for `column` and `interaction` sources at the artist level, the `planned` state
is not defined — these sources describe what happened at shows, not intent about the artist.

---

## Affinity contribution

**Amendment:** the originally ratified per-goal weighted model
(`G = Σ weight_i × completed_i`, weights summing to 1.0) is replaced by a **flat
diminishing series over completion events**. Rationale: photo parity with autographs
without a class taxonomy, and forkability — a fork adding a goal gets affinity
contribution with zero renormalization and zero code change. A 28-artist
book-and-hat double-eligibility overlap made the double-base question non-rare;
see `ISSUE_LOG.md` for the full decision record.

```
G = 1 − d^n        n = total completion events across all goals
                   d = config.yaml → badges.affinity.goals_decay (default 0.4)
```

The first completion of *anything* earns `1 − d` (0.6 at the default — the old hat
weight); the k-th adds `d^(k−1) − d^k`. Order- and type-independent, strictly
diminishing, asymptotic below 1.0 (the earned-max vs explicit-favorite (starred)
distinction is preserved).

**Completion events are counted per event, not per goal-boolean:**

| Source type | Event count |
|---|---|
| `event_log` | one per log row crediting the artist (attribution vocabulary applies). Book ×2 — APS and RHBS rows — is two events; two band members signing `of <band>` credits the band twice. |
| `column:Photo URL` | distinct photographed shows in the artist's deduped `show_log` (the photo badge metric — never `times_seen`) |
| other `column:` / `interaction:` | **0 for now** — per-artist event counts for these sources aren't derived by the builder; they render badges only. Extend when a goal needs it. |

**`weight` field is obsolete.** Ignored by the builder, which prints a warning if
any `show_goals` entry still carries one. Remove them from forked configs.

**Validator.** `goals_decay` must lie strictly between 0 and 1; the build fails
otherwise. The old sum-to-1.0 weight validator is retired with the weights.

**Affinity formula overall** (the three dials are unchanged):

```
base  = 0.35·T + 0.40·Seff + 0.25·G
score = base + (1 − base) · w · P        P = f + (1 − f)·(1 − d_p^(n−1)),  n ≥ 1
```

**Purchases (the P-term, #499).** Not a goal and not a fourth dial: a bonus that
closes part of the gap `base` leaves. It answers "did I buy from this artist?"
first and "did I keep buying?" second: the first purchase, a single track or an
album alike, earns `f` of the bonus, and each further one closes `1 − d_p` of what
is left. `n` is the artist's purchase weight from
`scripts/purchases.py` - 1 per distinct thing bought, plus `signed_bonus` for a
signed one - read from the items ledger, `data/items.tsv`: every row with `paid = Y`
counts, music and merch alike (a CD, a download, a poster, a shirt, something that
came in a VIP package), and so does a release received as a gift. Mementos, raffle
prizes and prints of Dan's own photos are in the ledger but are not purchases. "Signed" means the item has a row in
`data/show_goals/item_signatures.tsv`. The same release owned twice (a Bandcamp
album and its signed CD) counts once. `w`, `f`, `d_p` and `signed_bonus` are
`config.yaml → badges.affinity.purchases` (`weight`, `first`, `decay`, `signed_bonus`;
defaults 0.25, 0.7, 0.8, 0.5). An artist with no
purchases scores exactly `base`; the score stays below 1.0. The index carries the
counts as `purchases: {count, signed}` (or `null`). The map's settlement score reads
the same helper.

---

## Implementation history

The system shipped in three strict stages (S2 → S3 → S4), all landed. Notes that
remain load-bearing:

### S2 — Books split

- `autograph_books_combined.tsv` was renamed to `autograph_books_eligibility.tsv`;
  the second column header became `Eligible`; `Signed`/`Notes` columns were
  extracted out into the new `book_signatures.tsv` event log (hat pattern, with
  the extra `book` column). Signature dates were backfilled from research
  (18 events / 22 rows including attribution expansions).
- S2 landed together with S3 as a single atomic change (the delete of the
  combined file and the builder rewire that stops reading it were adjacent
  commits, squash-merged). The originally-planned S2 compat-read was never
  implemented — combining the stages made it unnecessary.

### S3 — Builder

- Book completion sourcing rewired to `autograph_books_eligibility.tsv`
  (In APS / APS Page / In RHBS + Eligible flag) plus `book_signatures.tsv`.
- Uniform attribution parser (`credit_targets`) applied to both hat and book
  event logs — this also fixed the pre-existing hat bug where `of <band>`
  credited only the band, dropping the signer.
- Per-show goal accomplishments baked into each artist's `show_log` entries so
  S4's row badges join client-side without extra fetches. Only `event_log`
  sources contribute; column/interaction goals stay per-row.
- **Fully-generic goal iteration deferred.** Completion tracking still
  hard-codes the two-goal (hat, book) case — separate `hat_completed` /
  `book_completed` structures. Generalizing to a single
  `completed_by_goal[goal_key]` map is a small refactor deferred until a new
  event-log goal ships.
- The `artists.tsv` `Hat Autograph` column was retired from the file and the
  builder read path before this stage landed.

### S4 — app.js row badges

- Retired `HAT:` / `BRING RHBS` / `BRING APS` note-string matching in
  `buildBadges` and both history-render sites.
- Row badges render from the config list + S3's baked `show_log` events.
- The `HAT:` / `BRING` note-strings stay in the data as inert human reminders;
  the ticket-receipt inbox routine continues writing `BRING` reminders to
  calendar descriptions (human-facing, doesn't drive badges). No data cleanup
  required — nothing parses the note-strings.

---

## Explicit non-goals

- **No merging of multiple bindings per goal** (YAGNI). One `source` per entry.
- **No config-driven state badges** (Seat / VIP / Group). Those stay code-fixed; config
  exposes thresholds and colors only, as today.
- **No per-book row-level badges.** The book row badge shows the artist's overall signed
  state; per-book detail (`In APS` / `APS Page` / `In RHBS` + signed states) remains
  modal-only via `badges.book_detail` (part of the frozen index schema — which also
  carries an additive top-level `aliases` map so alias-form names resolve to the
  canonical record; see the frozen-schema section in the data-write playbook).
- **Icons stay emoji strings.** No icon-path system, no font-icon integration.
- **No storage of `planned` state.** It's computed at render time from eligibility +
  upcoming + not-yet-completed. There is no `Goal Planned` column anywhere.

---

## Exit criterion

Deleting `data/show_goals/` **and** emptying `config.yaml → show_goals` yields a
badge-free but fully functional site. If either condition alone doesn't degrade
gracefully, the implementation has a bug.
