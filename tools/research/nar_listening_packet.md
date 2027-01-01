# NAR listening packet

The research writeup that goes with the evergreen Spotify playlist
**NAR Listening Packet**: https://open.spotify.com/playlist/1dDPq5LDxrxrThvWoxre2k

## How this works

- One playlist, refilled in place. When every artist in the current set has a
  verdict (promote, keep or decline), the tracks are removed and the next set goes in.
  There is no playlist per month and no archive playlist.
- A set is about 75 minutes of music: up to 3 tracks for an artist with a discography,
  1-2 for an emerging artist.
- This file is rewritten at each refill and describes the set that is in the playlist
  now. Earlier sets are in this file's git history.
- Selection order is the one in `tools/playbooks/FOLLOWS_PIPELINE.md` (NAR upkeep
  cadence): any artist Dan has flagged to hear first, then Bandcamp wishlist rows, then
  `active` rows with the oldest `reviewed` date, then the strongest `pending-review`
  signals. Owned music is not packeted.
- Verdicts are applied to `tools/research/follows/new_artist_research.tsv` and
  `follows_master.tsv` as usual; a keep gets `reviewed <date>` stamped in `Source`.

## Current set

Refilled 2026-12-28. 7 artists, 19 tracks, about 78 minutes.

Previous set (ruled 2026-12-26 and 2026-12-28): Jovin Webb, Reverend Peyton's Big Damn Band
and Davy Knowles promoted; Jerron Paxton and Indigenous ft. Mato Nanji kept; The Cinelli
Brothers and DeWolff declined. Natural Woman (DeWolff) went to the NAR bonus tracks playlist.
Toronzo Cannon was pulled ahead of the queue on 2026-12-26, heard with that set and promoted
on 2026-12-28.

| # | Artist | Why now | Tracks | Verdict |
|---|---|---|---|---|
| 1 | Matt Schofield | active, reviewed 2026-11-30 | 3 | promoted (2027-01-01) |
| 2 | Melody Angel | active, reviewed 2026-11-30 | 3 | kept, reviewed 2027-01-01 |
| 3 | Kyshona | active, reviewed 2026-11-30 | 2 | kept, reviewed 2027-01-01 |
| 4 | Weary Ramblers | active, no stamp; source 2026-07-03 | 2 | declined (2027-01-01); Tall Virginia Tree kept for NAR bonus tracks |
| 5 | J.T. Lauritsen & The Buckshot Hunters | active, no stamp; source 2026-07-03 | 3 | promoted (2027-01-01) |
| 6 | Candice Ivory | active, no stamp; source 2026-07-03 | 3 | |
| 7 | Doug MacLeod | active, no stamp; source 2026-07-03 | 3 | |

No artist was flagged to hear first, and no Bandcamp wishlist row is waiting, so the set
is the written queue from the last refill in order, less Toronzo Cannon.

Tracks were taken from the top of a Spotify track search on the artist name, which
roughly follows popularity; collaborations credited to another lead artist, seasonal
tracks, live duplicates and tracks over seven minutes were passed over. DMV dates below
come from the repo (the NAR row and `data/live_shows_potential.tsv`); tour pages were not
re-checked at this refill. Similar artists are the Last.fm list in
`data/artist_spotify.json`, with artists already in `follows_master` marked by tier.

### 1. Matt Schofield

- Signal: Hub City Vinyl 2026 calendar (2026-08-13); no proposed tier
- Genre: British blues-rock
- Links: [site](https://www.mattschofield.com) · [Spotify](https://open.spotify.com/artist/2X84rq2QtQimpEoY6Ms7JE) · no Bandcamp
- Tracks: Can't Catch My Breath (5:38) · Anything But Time (3:38) · Don't Know What I'd Do (4:12)
- Latest release: Many Moons, Vol. 1 (2025-05-18)
- DMV: none in the repo
- Similar: Oli Brown, Scott McKeon, Matt Schofield Trio, Buddy Whittington, Chris Duarte (in NAR)
- Note: his longer cuts (Black Cat Bone, Lay It Down, Every Day I Have The Blues) run over seven minutes and were passed over

### 2. Melody Angel

- Signal: Spotify playlist; Chicago Blues Festival headliner (3x); Big Blues Bender; no proposed tier
- Genre: Electric blues / blues-rock / soul
- Links: [site](https://melodyangelmusic.com) · [Spotify](https://open.spotify.com/artist/2dQw847lCmOlCnVCo3qegi) · no Bandcamp
- Tracks: Watch Me (3:58) · I'm Alright (4:15) · Your Person (2:48)
- Latest release: Dreamcatcher (2026-08-22)
- DMV: none in the repo
- Similar: Mika Mimura, Mike Freeman ZonaVibe, Winnie Dahlgren, Paul Gargiulo Band, Florian Poser (a thin Last.fm match; treat as noise)

### 3. Kyshona

- Signal: Spotify playlist; collaborators include Ruthie Foster and Keb' Mo'; no proposed tier
- Genre: Roots / folk / R&B / soul
- Links: [site](https://kyshona.com) · [Spotify](https://open.spotify.com/artist/6W2VAlwJmXUkGwOmtFCFUA) · no Bandcamp
- Tracks: The Echo (4:15) · Worried Mind (2:43)
- Latest release: We The People (Acoustic), single (2026-09-17)
- DMV: none in the repo
- Similar: Joy Clark, Lilli Lewis, Puneet Gabriel McCorrison, Tre Burt, Dom Flemons
- Note: two tracks to hold the set near 75 minutes; her top search results are mostly guest spots on other artists' tracks

### 4. Weary Ramblers

- Signal: 2026 IBC Solo/Duo winner and Best Solo/Duo Guitarist (Chad Elliott); Bender 2026; no proposed tier
- Genre: Americana / acoustic blues / folk duo
- Links: [site](https://www.wearyramblers.com) · [Spotify](https://open.spotify.com/artist/0IdBS2pDWcnNYVIaj1m76g) · no Bandcamp
- Tracks: Memphis, You & Me (4:03, with Sam Bush) · Tall Virginia Tree (3:52)
- Latest release: Driftwood (2025-10-31)
- DMV: none in the repo
- Similar: AJ Lee & Blue Summit, Valley Flower, Chatham Rabbits, Tray Wellington, The Foreign Landers
- Note: two tracks for an emerging act

### 5. J.T. Lauritsen & The Buckshot Hunters

- Signal: BMA 2026 International Blues Album winner (Still Be Friends); Tampa Bay 2027; no proposed tier
- Genre: Blue-eyed soul / blues (accordion, harmonica, B3)
- Links: [site](https://www.jtlauritsen.com) · [Spotify](https://open.spotify.com/artist/2Krddkkhkhg2FSbqQbKmp6) · no Bandcamp
- Tracks: How Come My Bulldog Don't Bark (4:01) · Still Be Friends (5:25) · More Days Like This (4:26, with Mike Farris)
- Latest release: LIVE FROM NOTODDEN 2026 (2026-10-30)
- DMV: none in the repo; the NAR row calls US dates rare, with cruise and festival bookings the realistic catch
- Similar: Reidar Larsen, B.B. & The Blues Shacks, Mississippi Heat, Rita Engedalen, Kjell Gustavsson
- Note: studio versions chosen over the live duplicates of the same songs

### 6. Candice Ivory

- Signal: BMA 2026 two-time nominee (Soul Blues Female; Instrumentalist - Vocals); no proposed tier
- Genre: Avant soul / blues / jazz vocalist
- Links: [site](https://candiceivory.com) · [Spotify](https://open.spotify.com/artist/3LvvxwFohFRBZ3iS3ocKmp) · [Bandcamp](https://candiceivory.bandcamp.com)
- Tracks: When The Levee Breaks (3:35) · Foolish Pleasure (4:42) · Me and My Chauffeur (3:33, with Charlie Hunter)
- Latest release: New Southern Vintage (2025-08-29)
- DMV: none in the repo
- Similar: Chris O'Leary, Bob Corritore, The Dig 3, Jontavious Willis (Medium), D.K. Harrell (Strong)
- Note: the NAR row marks her hat eligible

### 7. Doug MacLeod

- Signal: BMA 2026 Acoustic Album winner (Between Somewhere and Goodbye); twice in the Last.fm graph; no proposed tier
- Genre: Acoustic blues / storyteller
- Links: [site](https://www.doug-macleod.com) · [Spotify](https://open.spotify.com/artist/74TtiqgtscsnZGa84SHolz) · no Bandcamp
- Tracks: I'm Gone (3:12) · One Rib Short (4:03) · Between Somewhere and Goodbye (5:13)
- Latest release: Between Somewhere and Goodbye (2025-06-27)
- DMV: none in the repo
- Similar: Blues Company, Hans Theessink, Rory Block (in NAR), Eric Bibb (Medium), John Campbell

## Next in the queue

Checked 2026-12-28 against the NAR file, by the selection order above. Chris Duarte is
flagged to hear first (flagged 2026-12-28): his row was stamped `reviewed 2026-12-19`
without a packet listen, and he shares a bill with Indigenous at The Recher on 2027-06-05,
which is in potentials. No Bandcamp wishlist row is waiting. Every `active` row with a
`reviewed` stamp older than this month is now in the current set or ruled, so after him the
next refill takes the `active` rows that have never been stamped, oldest source first:

1. Chris Duarte (flagged to hear first)
2. Bill Kirchen (source 2026-07-30)
3. Charlie Parr (source 2026-07-30)
4. Anthony Gomes (source 2026-09-13)
5. Nick Moss Band (source 2026-09-13)
6. Turnpike Troubadours (source 2026-09-13)
7. Aynsley Lister (source 2026-09-21)
8. Skip Castro Band (source 2026-12-12)

The set stops wherever about 75 minutes lands. After those come the strongest
`pending-review` signals. Our Native Daughters is owned on Bandcamp and is ruled on without
a listen.
