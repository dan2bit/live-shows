# IMAGE_SERVER runbook

Operational runbook for the still-photo **image server** — the Immich instance that hosts curated concert stills (player portraits, memorabilia, pre-show selfies, artist photos) for the live-shows site, replacing the manual Google Photos share-link flow. Pipeline design and open decisions live in issue **#294**.

> **Secrets policy:** this document records only non-secret operational detail and the *location* of secrets. The Immich API key value, admin/account passwords, and Cloudflare credentials are **never** committed to any repo — they live in the password manager and, for the API key, the operator's local environment. See "API key" below.

## Domain & DNS

- **Registered domain:** `redhat-bootlegs.net`
- **DNS:** Cloudflare (free plan).
- **Registrar:** Cloudflare Registrar. Registered 2026-08-19 through **2027-08-20**, auto-renew **ON**. Billing alerts → `redhat.bootlegs@gmail.com`.
- **Records:**
  - **apex** → GitHub Pages (the live-shows site). **Live**: four A records to `185.199.108.153`, `.109.153`, `.110.153`, `.111.153`, **DNS-only (grey cloud)**. Pages serves the site and issues its own Let's Encrypt cert.
  - `www` → GitHub Pages. CNAME to `dan2bit.github.io`, **DNS-only (grey cloud)**. Not canonical and not wanted as a hostname — it exists because Pages runs a companion DNS check on `www` whenever the primary is an apex, reports `InvalidDNSError` when no record exists, and can withhold the certificate over it. With the record present, Pages folds `www` into the cert and redirects it to the apex on its own (the repo-root `CNAME` file names the apex as canonical).
  - `photos.redhat-bootlegs.net` → the Immich pod. **Live** (2026-08-22): CNAME to `natural-dodo.pikapod.net`, **DNS-only (grey cloud)**, registered as a custom domain in the PikaPods pod settings (PikaPods issues the Let's Encrypt cert). Grey cloud is required — PikaPods' domain verification and cert issuance need the CNAME visible in DNS and traffic hitting the pod directly; a proxied (orange) record masks the CNAME and breaks both. Add the Cloudflare record **first**, then add the domain in PikaPods (it verifies the CNAME at add-time).
  - **Sending records** (`send.` subdomain, plus DKIM) are written by Resend's Cloudflare integration for outbound mail from `redhat-bootlegs.net`. Do not hand-edit them. Note that `send.redhat-bootlegs.net` is a bounce-handling record set, **not** a sending identity — mail is sent from the apex.

### Proxy setting: grey vs orange

The rule is **not** "always grey cloud", though every record above happens to be grey:

- **Grey cloud (DNS only)** for anything that *serves content and owns its own certificate* — Pages and PikaPods both need to complete their own ACME challenge, and a proxied record masks the origin so issuance silently hangs "pending" with no error.
- **Orange cloud (proxied)** for *redirect-only hostnames*, which have no origin at all. A Cloudflare redirect rule cannot fire on a request Cloudflare never sees, so grey there resolves to nothing.

Getting either backwards fails confusingly rather than loudly.

### Moving the site to a new origin resets browser storage

The in-page editor keeps its GitHub PAT in `localStorage`, which browsers scope per **origin**. `https://dan2bit.github.io` and `https://redhat-bootlegs.net` are different origins, so the PAT (and any other client-side state) must be re-entered once after the cutover. Nothing is lost — the old value still sits under the old origin, which is itself worth clearing, since a working token in a browser store nobody visits is easy to forget about.

## Hosting — PikaPods

- **Provider:** PikaPods (managed open-source app hosting — no Docker/tunnel to run ourselves; a public HTTPS URL comes with the pod).
- **App:** Immich
- **Pod URL:** `https://natural-dodo.pikapod.net`
- **Account / billing email:** see password manager. Billing alerts → `dan2bit@gmail.com`.
- **Billing:** resource-based, ~$5.50/mo base at photos-only scale (storage is trivial for this library), drawn down from a **prepaid balance with no auto top-off** — the balance can run dry silently, so watch the low-balance alerts. Charges are tracked in the private repo → `hosting_costs.tsv`.

## Immich

- **Version:** v3.1.0 (as of 2026-08-22)
- **Public URL (canonical, for image links):** `https://photos.redhat-bootlegs.net`
- **Server base URL (API/CLI):** the custom domain or `https://natural-dodo.pikapod.net` both work — base only, **no** `/photos` and **no** `/api` suffix (tools append `/api` themselves; a browser redirects `/` → `/auth/login` when signed out, or `/photos` when signed in — both normal). Prefer the custom domain as the canonical host so links written into the show library sit on the stable hostname.
- **Admin user:** `dan2bit@gmail.com`
- **Admin password:** password manager (not stored here).
- **Storage template:** enabled — `{{y}}/{{y}}-{{MM}}-{{dd}}/{{filename}}` (date-keyed on capture time; albums and tags live in the database, never in the file path, so multi-homing a photo across albums/tags is unaffected).
- **Server Storage widget:** the TiB figure reflects the shared PikaPods **host disk**, not your data or quota — ignore it. Real per-user usage is under Administration → Server Stats; your capacity limit is the pod's storage allocation in the PikaPods dashboard.

## Mobile capture — manual upload

The Immich app on the Pixel runs **alongside** Google Photos (non-destructive; both read the same on-device storage). We deliberately do **not** use auto-backup, because:

- Immich has **no photos-only option** — auto-backup is per device *album* and uploads videos too, and concert video belongs on YouTube, not here.
- The app sees **on-device folders** (Camera, Screenshots), **not** Google Photos cloud albums (e.g. "Player Portraits"), so there's no clean way to auto-select just the curated stills.

Instead, upload curated stills **manually, per show**:

1. App → **Library → "On this device"** → open the local album (Camera).
2. Select just the keeper stills for that show.
3. Tap **Upload** in the bottom menu.

Notes: grant Android **"Allow all"** photos/videos permission (not "Selected"), or the app can't see the roll. Immich uploads the **on-device original**, so keep originals on the phone — don't let Google "free up space" purge them first. This manual step will fold into the **photo-reminder workflow rewrite** (#294): the per-show reminder will prompt the upload and then capture the resulting Immich link into the show library.

_Ref: Immich mobile app docs — <https://docs.immich.app/features/mobile-app/>_

## API key (for immich-go / automation)

- **The value is not stored here or in any committed file — by design.** It lives only in the operator's environment as `IMMICH_API_KEY` (exported in the shell for a run). Recover from the password manager if lost, or rotate (below).
- **Key label:** `immich-go import`
- **Scopes granted** — the verified full set a *default* `immich-go upload from-google-photos` run needs:
  - `asset.upload`, `asset.read`, `asset.update`, `asset.copy`
  - `album.create`, `album.read`, `album.update`
  - `albumAsset.create`
  - `tag.create`, `tag.asset`
  - `stack.create`
  - `job.create`
  - `server.about`, `user.read`
- **Why the non-obvious ones** (each caused a 403 that halted the run until granted):
  - `asset.update` — immich-go PUTs the sidecar caption/date onto each asset after upload.
  - `asset.copy` — edited-version / duplicate handling (replaces the deprecated `replaceAsset`).
  - `tag.create` + `tag.asset` — the default `--takeout-tag` / `--people-tag` behavior tags assets on import.
  - `stack.create` — stacks burst and `-edited` pairs (default `--manage-*` behavior).
  - `job.create` — pauses/resumes server jobs around the import.
- **Where to manage it:** Immich → avatar (top-right) → **Account Settings** → **API Keys** (or `/user-settings`). This is a *personal* setting, not the Administration panel.
- **Rotation:** editing a key's scopes in place does **not** change the token; deleting and recreating **does**. To rotate, delete the key, create a new one with the same scopes, and update `IMMICH_API_KEY` in the local environment.
- **Automation key:** the `photos` module uses a **separate least-privilege key** — see the next section. This import key stays import-only.

## Automation key + `photos` module

The repo's Immich tooling is `tools/photos/immich.py` — a stdlib-only REST wrapper + CLI (mirrors the `tools/youtube` pattern). It reads `IMMICH_API_KEY` (and optionally `IMMICH_URL`) from the environment or `tools/photos/.env` (gitignored via the global `.env` rule). The canonical public host is the built-in default URL.

> **Key precedence gotcha:** a value already exported in the shell **wins over `tools/photos/.env`** — a stale `export IMMICH_API_KEY` from an immich-go session silently answers with the import key's scopes. `verify` reports `key_source` and flags shadowing explicitly; `unset IMMICH_API_KEY` to fall back to the file.

### Key scopes (label: `photos automation`)

Read/search core: `asset.read` (metadata search, asset detail, OCR read), `asset.view` (thumbnail bytes for visual ID), `server.about` (verify smoke-test).
Tags: `tag.create`, `tag.read`, `tag.asset`, plus `tag.update`/`tag.delete` for taxonomy cleanup (droppable for a tighter key).
Albums: `album.create`, `album.read`, `albumAsset.create`, plus optional `album.update`.
Shared links: `sharedLink.create`, `sharedLink.read` (list-before-mint keeps re-runs from duplicating links).
People/faces: `person.read`; add `face.read` only if person-asset reads 403 without it.

**Deliberately excluded:** `asset.upload`, `asset.update`, `asset.copy`, `asset.delete`, `stack.create`, `job.create`, `sharedLink.update`/`delete`, and all admin scopes — this key can classify, collect, and link but can never modify or destroy a photo. Server job runs (OCR/faces backfill) go through the Admin → Jobs UI, not this key.

### CI key (label: `photo close (CI)`)

A **third** key, held only as the `IMMICH_API_KEY` Actions secret on `dan2bit/live-shows` and used only by `close-photo-issue.yml`. Scopes: `asset.read`, `album.create`, `album.read`, `albumAsset.create`, `sharedLink.create`, `sharedLink.read`, `tag.create`, `tag.read`, `tag.asset`, `server.about`. Nothing else — it can file a photo into albums and mint album links, and can never upload, modify, tag-delete or destroy anything.

- Set/rotate: `gh secret set IMMICH_API_KEY --repo dan2bit/live-shows` (paste the value at the prompt). Rotation is delete + recreate in Immich, then `gh secret set` again; editing scopes in place does not change the token.
- The local `photos automation` key never goes into GitHub. Fork PRs cannot read repo secrets, and the workflow additionally gates on `author_association == 'OWNER'` — a stranger's comment cannot spend this key.
- If the job reports `IMMICH_API_KEY secret is not set`, the secret is missing, not the key wrong; a wrong key surfaces as a 403 from the first album call.

### Caption key (label: `photo captions`)

A **fourth** key, used only by `tools/photos/captions.py`, the one script in this repo that can change a photo. Scopes: `asset.read`, `asset.update`. Nothing else.

- It exists so the `photos automation` key can stay unable to modify anything. `asset.update` covers capture date, location, favourite and visibility as well as the description, and a description typed in Immich lives only in its database, so an overwrite has no undo. Keeping that scope on a key that one script loads means a filing run cannot do it by accident.
- Held as `IMMICH_CAPTION_KEY` in `tools/photos/.env` beside `IMMICH_API_KEY`. Add the line in an editor so the value stays out of shell history. Never exported in the shell, never a GitHub secret; no workflow runs `captions.py`.
- Create: Immich -> avatar -> **Account Settings** -> **API Keys** -> **New API Key**, name `photo captions`, the two scopes above. Rotation is delete + recreate, then replace the line in `.env`.
- `captions.py` refuses to run a write if `IMMICH_CAPTION_KEY` holds the same value as `IMMICH_API_KEY`.

```
python3 tools/photos/captions.py verify
python3 tools/photos/captions.py audit --album "Guitar Gods" --since 2026-12-01 --out /tmp/captions.tsv
python3 tools/photos/captions.py apply /tmp/captions.tsv --dry-run
python3 tools/photos/captions.py apply /tmp/captions.tsv
```

`audit` and `apply --dry-run` run on the automation key and write nothing. A real `apply` writes the description field only, skips a photo that already has one unless `--replace`, refuses text that reads as a filing hint (`show 2026-08-25 ...`) unless `--allow-hint`, and appends each previous value to `tools/photos/captions_undo.tsv` (gitignored), which is itself an apply file: `apply tools/photos/captions_undo.tsv --replace` puts a run back. The suggested captions in an audit file are a start to edit, not finished text.

### Module quick reference

```
export IMMICH_API_KEY='...'                       # never commit
python3 tools/photos/immich.py verify              # version + key smoke-test
python3 tools/photos/immich.py tags --bootstrap    # seed kind/, memorabilia/, signed
python3 tools/photos/immich.py search --taken-after 2026-03-11T00:00:00.000Z --taken-before 2026-03-11T23:59:59.999Z
python3 tools/photos/immich.py thumb <asset-id> --out /tmp/peek.jpg
python3 tools/photos/immich.py ocr <asset-id>
python3 tools/photos/immich.py tag artist/sue-foley <asset-id> ...
python3 tools/photos/immich.py link --assets <id> [<id> ...]
python3 tools/photos/immich.py seed-crosswalk      # backfill working file

python3 tools/photos/show_photos.py audit          # read-only: what does not line up
python3 tools/photos/show_photos.py sync --dry-run # plan album/link materialisation
python3 tools/photos/show_photos.py sync --write   # apply, and write the library rows
python3 tools/photos/show_photos.py add --asset <id-or-link> --show 2026-08-25 \
    --artist "Ghalia Volt" --subtype pick --signed --write   # kind comes from the upload album
    # repeat --artist for a photo of more than one act (a poster both bands signed)
python3 tools/photos/show_photos.py queue                   # the backlog page: every upload-album
    # photo with no show/ tag, grouped by show, filed in batches; also expected-vs-filed per
    # open Photos: issue. --since DATE|all, --root DIR when run from a worktree (#481)
python3 tools/photos/show_photos.py queue --list            # the same as text
```

A description typed in the Immich app when uploading is read as a hint before
tagging: `show 2026-10-16`, `artist "Autumn Nicholas"`, `subtype=setlist signed`,
`kind=with-artist`. It assigns what the capture date cannot (memorabilia shot at
home, a photo from after midnight) and pre-fills the queue card. Tags stay the
source of truth; the hint is never consulted after tagging.

- **Filing from the phone** goes through one `Photos:` issue per show (template: `.github/ISSUE_TEMPLATE/photo.md`), one comment per photo, link first, then tokens: `artist="..."`, `subtype=LEAF`, `item=N`, `signed`, `detail`, `close`. The kind is never typed - it is the upload album the photo sits in. `subtype` is exactly one of `setlist cd vinyl poster pick ticket autograph-book photo-print hat other`; anything else is refused with the list.

- **Album rules** (the docstring in `show_photos.py` is authoritative): one show album per date, `<date> <headliner>`, found by date prefix, always created; one artist album per photographed artist holding every photo from every night that artist was in frame; the five upload albums double as kind albums. Every album carries exactly one share link, minted on first need and reused forever — the stored library URL must never be re-minted.
- **Memorabilia** takes its show date from the issue title (or `--show`), never from the capture date - the capture date is the photo session. The picture is filed by the pipeline; the item itself lives in the items ledger (`data/items.tsv`).
- **Item photos:** `item=N` on an issue comment, or `show_photos.py add --asset <link> --item N --write`, files a picture of ledger item N: show, artist, subtype and `signed` come from the item's row and its signatures, the photo must sit in the Concert memorabilia album, and the photo's own `/share/` link is stored on the item. `python3 tools/items/ledger.py needs-photo` lists received physical items with no photo (`--signed`, `--since DATE`, `--kind K`, `--markdown` for an issue checklist); `ledger.py show N` prints one item; `ledger.py set-photo N <link>` records a link without touching Immich, which is the path for an item that never passed through a show.

- **Shared-link defaults:** `allowDownload=true`, `showMetadata=false`, no expiry — viewers can save photos, but capture time/device/location EXIF stays private (parity with the old Google Photos shares).
- **Taxonomy:** `tags --bootstrap` creates the standard facets — `kind/{with-artist,performance,memorabilia,selfie,crowd}`, `memorabilia/{setlist,cd,vinyl,poster,pick,ticket,autograph-book,photo-print,hat,other}`, and flat `signed`. Hat detail is a memorabilia subtype, not a kind. `show/<year>/<date>`, `artist/<slug>`, and `venue/<slug>` tags are created on demand via `tag`/`--ensure` (slugs must match the show-library slug rules).
- **Crosswalk seeding:** `seed-crosswalk` enumerates every Google Photos link across `data/show_goals/artist-photos.tsv`, `data/live_shows_current.tsv`, `data/history/*.tsv`, and `data/items.tsv` into `tools/photos/backfill_crosswalk.tsv` — one row per distinct link (shared links merge their sources), existing rows always preserved so confirmed matches are never re-litigated. `--no-immich` seeds offline; with the key set it also prefills same-day capture-date candidates.

## Seed migration (Google Photos → Immich)

- **Tool:** immich-go v0.32.0 (macOS `Darwin_arm64` binary; clear Gatekeeper quarantine with `xattr -d com.apple.quarantine ./immich-go`). Reads Google Takeout **zips directly** — do not unzip, do not use the Immich web uploader (it ignores the metadata sidecars).
- **Command:**

  ```
  export IMMICH_API_KEY='...'      # never commit
  immich-go upload from-google-photos \
    --server=https://photos.redhat-bootlegs.net \
    --api-key="$IMMICH_API_KEY" \
    --include-type=IMAGE \
    --include-partner=false --include-trashed=false \
    /path/to/takeout-*.zip
  ```

- `--include-type=IMAGE` keeps bootleg videos out (those live on YouTube). Captions and Google album membership are carried across from the `*.supplemental-metadata.json` sidecars.
- **Log file:** `~/Library/Caches/immich-go/immich-go_<timestamp>.log`

## Post-import: drain the Jobs queue

immich-go pauses Thumbnail Generation, Metadata Extraction, Face Detection, and Smart Search during the import and resumes them at the end. On a small pod they backlog and drain slowly — expect "Error Loading Image" grid tiles and wrong aspect ratios until they finish (the originals still open; only the derived thumbnails/metadata lag).

- Watch progress at Administration → **Jobs**. Let Thumbnail Generation and Metadata Extraction drain to 0 waiting.
- Don't hit **Clear** (wipes the queue) or **Pause**, and don't queue **All** on top of a running backlog.
- Once those two are clean, run **Face Detection** then **Smart Search** (they enable search and the artist/portrait face-clustering). Then run **OCR** with **Missing** — auto-OCR only covers new uploads, so the imported batch needs this one-time pass before OCR search/read returns anything for it.
- **Two "minimum faces" settings exist and BOTH matter** (field-found): Administration → Machine Learning → Facial Recognition → *Minimum recognized faces* governs **clustering** (which person records get created), while the per-user **Account Settings → Features → People → Minimum Faces** (default 3) governs which people the People page and `GET /people` **display**. Singleton artist clusters — a face seen in only one photo, common for one-shot artist photos — need **both set to 1**. With only the admin setting lowered, single-face people exist (visible in each photo's info panel, counted in the API's `total`) but vanish from every listing. When re-clustering after a threshold change, run Facial Recognition with **All** (Missing skips already-processed faces); never **Reset** on Face Detection — it wipes face data including named people.
- A *failed* count (vs. a backlog) signals the pod is underpowered — consider a memory bump.

## Secrets — do not commit

The Immich API key value, Immich admin password, PikaPods account password, and Cloudflare credentials all live in the password manager / local env only. This runbook and every repo file record only non-secret config and secret *locations*.

## Related

- **#294** — still-photo pipeline design & open decisions (public repo)
- **#293** — Changedetection/RSSHub on the same PikaPods account
- **Cost ledger** — `dan2bit/live-shows-private → hosting_costs.tsv`
