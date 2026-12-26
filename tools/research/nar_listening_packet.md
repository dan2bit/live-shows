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

Refilled 2026-12-23. 7 artists, 19 tracks, about 77 minutes.

Previous set (ruled 2026-12-22 and 2026-12-23): Sister Sparrow & The Dirty Birds (also fast
track), Janiva Magness, The Cold Stares and Ronnie Baker Brooks promoted; Indiara Sfair kept;
Della Mae and Lance Lopez declined. Boston Town (Della Mae) went to the NAR bonus tracks
playlist.

| # | Artist | Why now | Tracks | Verdict |
|---|---|---|---|---|
| 1 | Jovin Webb | active, reviewed 2026-11-30 | 3 | promoted (2026-12-26) |
| 2 | Jerron Paxton | active, reviewed 2026-11-30 | 2 | kept, reviewed 2026-12-26 |
| 3 | Reverend Peyton's Big Damn Band | active, reviewed 2026-11-30 | 3 | promoted (2026-12-26) |
| 4 | The Cinelli Brothers | active, reviewed 2026-11-30 | 3 | declined (2026-12-26) |
| 5 | DeWolff | active, reviewed 2026-11-30 | 3 | declined (2026-12-26); Natural Woman kept for NAR bonus tracks |
| 6 | Indigenous ft. Mato Nanji | active, reviewed 2026-11-30 | 2 | |
| 7 | Davy Knowles | active, reviewed 2026-11-30 | 3 | |

No artist was flagged to hear first. The one Bandcamp wishlist row, Josh Okeefe, was heard
and kept in the set ruled 2026-12-20, so the set starts at the oldest `reviewed` date.

Tracks were taken from the top of a Spotify track search on the artist name, which
roughly follows popularity; collaborations credited to another lead artist and tracks
over seven minutes were passed over. DMV dates below come from the repo (the NAR row and
`data/live_shows_potential.tsv`); tour pages were not re-checked at this refill.
Similar artists are the Last.fm list in `data/artist_spotify.json`, with artists already
in `follows_master` marked by tier.

### 1. Jovin Webb

- Signal: BMA 2025 Best Emerging Artist nominee; no proposed tier
- Genre: Contemporary blues / soul
- Links: [site](https://www.jovinwebb.com) · [Spotify](https://open.spotify.com/artist/7tPs43oKJNTRvGr6IQ8N9k) · no Bandcamp
- Tracks: Gunpowder & Lead (3:11) · Drunk on Your Love (3:43) · Pray For Me (4:25)
- Latest release: Son of a Sinner (2026-09-18)
- DMV: none in the repo
- Similar: Heavydrunk, Mick Clarke, Toronzo Cannon (in NAR), Sari Schorr, Eric Johanson (Strong)

### 2. Jerron Paxton

- Signal: BMA 2025 Acoustic Album nominee; KTBA Alaska 2025; no proposed tier
- Genre: Pre-war blues / ragtime / old-time
- Links: [site](https://www.jerronpaxton.com) · [Spotify](https://open.spotify.com/artist/6UjmSUS82bBSEjsybZkVc2) · no Bandcamp
- Tracks: What's Gonna Become of Me (3:49) · So Much Weed (4:07)
- Latest release: Things Done Changed (2024-10-18)
- DMV: none in the repo
- Similar: Jontavious Willis (Medium), Frank Fairfield, Frank Proffitt, Carling & Will
- Note: two tracks because the rest of the top results are guest spots on other artists' records

### 3. Reverend Peyton's Big Damn Band

- Signal: KTBA XI 2026; played Rams Head On Stage 2026-04-29 (passed that time, watching for a return visit); no proposed tier
- Genre: Country blues / roots / blues-rock
- Links: [site](https://www.reverendpeytonsbigdamnband.com) · [Bandcamp](https://reverendpeytonsbigdamnband.bandcamp.com) · [Spotify](https://open.spotify.com/artist/6Ec85Uubz3lO7BIEvcBfZK) (listed on Spotify as "The Reverend Peyton's Big Damn Band")
- Tracks: Poor Until Payday (3:53) · Clap Your Hands (4:29) · Pot Roast and Kisses (5:01)
- Latest release: Honeysuckle (2025-02-21)
- DMV: none in the repo
- Similar: William Elliott Whitmore, Seasick Steve, Muireann Bradley (Strong), The Dead South, The Devil Makes Three (Strong)

### 4. The Cinelli Brothers

- Signal: KTBA XI 2026; no proposed tier
- Genre: Blues-rock / rhythm and blues
- Links: [site](https://www.thecinellibrothers.com) · [Bandcamp](https://thecinellibrothers.bandcamp.com) · [Spotify](https://open.spotify.com/artist/25Sjy5qO63Dpa7nqHjTTNF)
- Tracks: Married Woman (3:55) · See About Me (3:33) · Don't Need No Favor (3:34)
- Latest release: Fresco (2026-10-01)
- DMV: none in the repo
- Similar: Mud Morganfield, John Primer (Medium-Strong), Ian Siegal, Big Walter Horton's Blues Harp Band, Jimmy Burns
- Note: London-based; the NAR row says they tour the USA but are mainly in Europe

### 5. DeWolff

- Signal: KTBA XII 2027 early announce; no proposed tier
- Genre: Blues-rock / psychedelic rock / roots
- Links: [site](https://www.dewolffmusic.com) · [Bandcamp](https://dewolff.bandcamp.com) · [Spotify](https://open.spotify.com/artist/1OHnmln4huMiBLyxBHNx0k)
- Tracks: Full Moon Ritual (3:58) · Natural Woman (3:06) · Let's Stay Together (3:02)
- Latest release: Fuego! (2025-12-04)
- DMV: none in the repo
- Similar: Blues Pills, Radio Moscow, Monster Truck, Siena Root, Colour Haze (none in follows_master)
- Note: Dutch trio, mainly European touring; Natural Woman and Let's Stay Together share titles with soul standards and are probably covers (not checked)

### 6. Indigenous ft. Mato Nanji

- Signal: Hub City Vinyl 2026 calendar (2026-05-17); no proposed tier
- Genre: Native American blues-rock
- Links: [site](https://www.indigenousmusic.com) · [Spotify](https://open.spotify.com/artist/6NuIyLtqJr16cky7Dup4d5) (listed on Spotify as "Indigenous") · no Bandcamp
- Tracks: Grey Skies (5:03) · Don't Let Them Drive You Away (5:46)
- Latest release: the Spotify cache shows 3 Skulls and the Truth (2012-09-25), a collaboration; the NAR row names Hoka Hey (2019)
- DMV: none in the repo
- Similar: no Last.fm data cached
- Note: two tracks because the songs run long

### 7. Davy Knowles

- Signal: Hub City Vinyl 2026 calendar (2026-09-17); no proposed tier
- Genre: Blues-rock
- Links: [site](https://www.davyknowles.com) · [Spotify](https://open.spotify.com/artist/4yiPHMcw2R2SKfIsMuatfB) · no Bandcamp
- Tracks: Oxford, Ms (3:19) · Raging Sea (6:05) · Never Gonna Be the Same (2:43)
- Latest release: Live, Vol. 1 (2026-08-14)
- DMV: none in the repo
- Similar: When Rivers Meet, Bernard Allison, Joanne Shaw Taylor (Strong), Walter Trout (Strong), Danny Bryant

## Next in the queue

Checked 2026-12-26 against the NAR file, by the selection order above. Nobody is flagged
to hear first. The only Bandcamp wishlist row, Josh Okeefe, was heard and kept on
2026-12-20, so he is not packeted again. The next refill, in order:

1. Matt Schofield (`active`, reviewed 2026-11-30)
2. Toronzo Cannon (`active`, reviewed 2026-11-30)
3. Melody Angel (`active`, reviewed 2026-11-30)
4. Kyshona (`active`, reviewed 2026-11-30)
5. Weary Ramblers (`active`, no `reviewed` stamp; source 2026-07-03)
6. J.T. Lauritsen & The Buckshot Hunters (`active`, no stamp; source 2026-07-03)
7. Candice Ivory (`active`, no stamp; source 2026-07-03)
8. Doug MacLeod (`active`, no stamp; source 2026-07-03)

The set stops wherever about 75 minutes lands, so 7 and 8 may slip to the refill after.
Then: Bill Kirchen and Charlie Parr (source 2026-07-30); Anthony Gomes, Nick Moss Band and
Turnpike Troubadours (2026-09-13); Aynsley Lister (2026-09-21); then the strongest
`pending-review` signals. Our Native Daughters is owned on Bandcamp and is ruled on without
a listen.
