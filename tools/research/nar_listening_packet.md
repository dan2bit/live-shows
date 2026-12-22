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

Refilled 2026-12-21. 7 artists, 19 tracks, about 74 minutes.

Previous set (ruled 2026-12-20): Corey Harris and Jade MacRae promoted; Sugar Harp and
Josh Okeefe kept; Hannah Cohen, Dale Ann Bradley and Jon Wilks declined.

| # | Artist | Why now | Tracks | Verdict |
|---|---|---|---|---|
| 1 | Della Mae | flagged to hear first (2026-12-14); Hamilton Live date is a Choose | 3 | declined (2026-12-22); Boston Town kept for NAR bonus tracks |
| 2 | Sister Sparrow & The Dirty Birds | active, reviewed 2026-11-30 | 3 | promoted + fast track (2026-12-22) |
| 3 | Indiara Sfair | active, reviewed 2026-11-30 | 1 | |
| 4 | Janiva Magness | active, reviewed 2026-11-30 | 3 | promoted (2026-12-22) |
| 5 | Lance Lopez | active, reviewed 2026-11-30 | 3 | |
| 6 | The Cold Stares | active, reviewed 2026-11-30 | 3 | |
| 7 | Ronnie Baker Brooks | active, reviewed 2026-11-30 | 3 | |

Tracks were taken from the top of a Spotify track search on the artist name, which
roughly follows popularity. DMV dates below come from the repo (the NAR row and
`data/live_shows_potential.tsv`); tour pages were not re-checked at this refill.
Similar artists are the Last.fm list in `data/artist_spotify.json`, with artists already
in `follows_master` marked by tier.

### 1. Della Mae

- Signal: HFTB weekly 2026-12-12; proposed tier Strong
- Genre: Bluegrass / Americana
- Links: [site](https://dellamae.com) · [Bandcamp](https://dellamae.bandcamp.com) · [Spotify](https://open.spotify.com/artist/4v6KHXXFsmn8oREWFyodCh)
- Tracks: Magic Accident (3:52) · Ain't No Ash Will Burn (4:18) · Boston Town (3:24)
- Latest release: Magic Accident (2026-01-23, Compass Records)
- DMV: Hamilton Live, Washington DC, Sat 2027-03-06 - in potentials as Choose, on sale
- Similar: no Last.fm data cached
- Note: female-fronted - check hat eligibility if promoted

### 2. Sister Sparrow & The Dirty Birds

- Signal: Gnoosic notable (ex.8); no proposed tier
- Genre: Soul / Funk / Rock
- Links: [site](https://www.sistersparrow.com) · [Bandcamp](https://sistersparrow.bandcamp.com) · [Spotify](https://open.spotify.com/artist/5kah03Pzp6s8eD8vRIhdfL) (listed on Spotify as "Sister Sparrow")
- Tracks: Mama Knows (3:32) · Sugar (3:02) · Gold (3:14)
- Latest release: Gold (2018-10-12); the NAR row says a new album is in progress
- DMV: none in the repo
- Similar: Mingo Fishtrap, JJ Grey, Love in Stockholm (none in follows_master under those names; JJ Grey & Mofro is tracked)

### 3. Indiara Sfair

- Signal: Gnoosic notable (ex.10); no proposed tier
- Genre: Blues harmonica / Brazilian blues
- Links: [teaching site](https://harmoniclass.com) · [YouTube](https://youtube.com/c/indiarasfair) · [Spotify](https://open.spotify.com/artist/5WfHQfrrbcQ3AYCcdUvPFh) · no Bandcamp
- Tracks: Improvisation in Cm (3:19)
- Latest release: INTO THE WIND (2026-04-17)
- DMV: none in the repo
- Similar: Juzzie Smith, Floyd Lee, Lloyd Spiegel, Manuel Galvin, The Bluesbones (none in follows_master)
- Note: a harmonica player rather than a guitarist; one track because most of her Spotify catalog is guest spots

### 4. Janiva Magness

- Signal: Gnoosic notable (ex.4); no proposed tier
- Genre: Blues / Soul / Americana
- Links: [site](https://www.janivamagness.com) · [Bandcamp](https://janiva-magness.bandcamp.com) · [Spotify](https://open.spotify.com/artist/3igRFmvurYBLvQ4aYliwXg)
- Tracks: Walkin' In The Sun (3:56) · Masterpiece, with Joe Bonamassa (3:36) · You Were Never Mine (4:36)
- Latest release: Truth In The Room - The Clearmountain Sessions (Live) (2026-08-07)
- DMV: none in the repo
- Similar: Ruthie Foster (Strong), Danielle Nicole (Strong), Mike Zito (Strong), Joanne Shaw Taylor (Strong), Shemekia Copeland (Strong) - all five already followed
- Note: female artist - check hat eligibility if promoted

### 5. Lance Lopez

- Signal: Gnoosic notable (ex.4); no proposed tier
- Genre: Texas blues-rock
- Links: [site](https://www.lancelopezguitarist.com) · [Bandcamp](https://lancelopez.bandcamp.com) · [Spotify](https://open.spotify.com/artist/76NkugbfY4BcWwrdxsahhm)
- Tracks: Easy To Leave (4:32) · One Half Hour (4:18) · Hard Time (4:13)
- Latest release: Two Wolf (2025-06-06)
- DMV: none in the repo
- Similar: Stoney Curtis Band, Michael Katon, Blindside Blues Band, Buddaheads, Craig Erickson (none in follows_master)

### 6. The Cold Stares

- Signal: KTBA Alaska 2025; no proposed tier
- Genre: Blues-rock (two-piece)
- Links: [site](https://www.thecoldstares.com) · [Bandcamp](https://thecoldstares.bandcamp.com) · [Spotify](https://open.spotify.com/artist/0hLLs7dOw0Z1XBFFrLSDln)
- Tracks: Eula Mae (4:12) · In The Night Time (3:08) · Heavy Shoes (3:11)
- Latest release: Texas (2026-05-01)
- DMV: Jammin' Java, Vienna VA, Sat 2027-04-24 - in potentials as Pass (added 2026-12-19)
- Similar: Tyler Bryant & The Shakedown (in NAR), Goodbye June, Jared James Nichols (Medium), Kenny Wayne Shepherd Band (Strong), Robert Jon & the Wreck (Strong)

### 7. Ronnie Baker Brooks

- Signal: BMA 2025 winner, Contemporary Blues Male + Album; no proposed tier
- Genre: Electric blues / Chicago blues
- Links: [Spotify](https://open.spotify.com/artist/1R61o55489TKal84OYdcnI) · no Bandcamp · the Official Site cell in NAR (`ronniebakerbrownsmusic.com`) looks misspelled and needs checking
- Tracks: Doing Too Much, with Big Head Todd Mohr (4:18) · Times Have Changed, with Al Kapone (5:18) · Show Me, with Steve Cropper (3:59)
- Latest release: Blues In My DNA (2024-10-11)
- DMV: none in the repo
- Similar: Scott Holt, Bill Perry, Craig Erickson, Wes Jeans, Hitman Blues Band (none in follows_master)
- Note: brother Wayne Baker Brooks is also in NAR (pending-review)

## Next in the queue

By the same order, the next refill starts with: Jovin Webb, Jerron Paxton, Reverend
Peyton's Big Damn Band, The Cinelli Brothers, DeWolff (all `active`, reviewed
2026-11-30). Our Native Daughters is owned on Bandcamp and is ruled on without a listen.
