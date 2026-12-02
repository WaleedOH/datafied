# Datafied

Automated Instagram page (@thedatafied) that publishes eight data visuals a day from public sources. Three are
about AI; of the other five, about 4 in 10 are on the United States and 6 in 10 on the world.

## How a post is made

1. **AI or general**: the 11:00, 15:00 and 19:00 slots are AI posts; the others are general.
   **US or world** (general slots): if fewer than 40% of the last 10 general posts were about the US, this post is a
   US post (a US state topic, or the US next to its peers); otherwise a world post. If nothing passes, it switches
   rather than skips. **Candidates**: up to 8 topics or stories not posted in the last 30 days, mixed themes (for AI:
   models, benchmarks, compute, money), avoiding the previous post's theme.
2. **Data guardrails** (code, no AI) on every candidate:
   - source integrity: at least 80 countries (50 states), data at most 4 years old, values inside a plausible range
   - history: no implausible year-over-year jump for any country shown
   - second source: shown values must agree with Our World in Data where it covers the topic; IMF figures are
     compared with the World Bank on a year both publish, countries where they disagree are left out (and the
     slide says how many), and the topic fails if more than 15% disagree
   - stories (AI and history): minimum items, freshness in days, ranges, order and duplicates; Epoch AI estimates
     marked "Speculative" are never used; long-run world series are checked against the World Bank
   - each format's own checks (map coverage, a 2000 baseline for "change", group figures for regions, ...)
3. **Editor agent** picks the topic and the format that tells its story best, from the formats its data supports.
   Formats (see `datafied/formats.py`): ranking, map (world or US states), change since 2000, regions,
   income groups, distribution, the 10 most populous countries or states, the US next to its peers, and for
   stories (`datafied/stories.py`) a top-10 leaderboard or a line over time (log scale for AI compute).
   Every post also gets a "Behind the numbers" slide: what the figure measures and why it varies, from
   hand-written text in `datafied/context.py` (never generated).
4. **Slides** are rendered by code straight from the dataset. No AI touches a number on a slide.
5. **Writer agent** drafts the caption from the format's fact sheet. Code then checks that every number in
   the caption appears in the fact sheet, and enforces the style rules (banned phrases, at most one emoji,
   3-6 hashtags, no exclamation marks). Two rewrites are allowed, then a fixed template is used.
6. **Reviewer agent** independently inspects the finished slides and caption against the fact sheet, and
   must transcribe the cover card correctly as proof it read the images. Nothing is published without it.
7. If a post fails anywhere, the next candidate is tried (up to 3). If none passes, nothing is posted for that slot.

Every run saves the slides, caption, data snapshot and a full check report to `output/<date>-<slot>/`.

**Reels**: the 13:00 and 19:00 posts go out as Reels. `reel.py` turns the reviewed slides (unchanged) into a
vertical video and `music.py` composes its background music in code, so there is no copyright risk. The video
is uploaded straight to Instagram and never stored in this repository. If the Reel fails to render, fails its
checks (length, size, frame size) or fails to upload, that slot posts the carousel instead.

## Where it runs

On the owner's always-on Windows PC. Windows Task Scheduler (task "Datafied posts", set up by
`register_task.ps1`) starts `run_daily.ps1` 45 minutes before each post and at every logon. Posts go out every
two hours from 07:00 to 21:00: preparation takes about 40 minutes and the publisher waits for the exact time.
`pipeline due` decides which slot is due; one missed during a restart still posts if it is at most 1 hour late,
and a run that overruns checks once more for a slot that came due meanwhile.

The agents run through Claude Code in headless mode (`claude -p`), using the signed-in Claude account, so
no API key is needed. Charts are drawn by code (`slides.py`, with d3 for maps) and rendered to images with the
Edge browser already on the PC. Instagram only accepts images by public URL, so the script pushes each post's
slides (and only post artifacts, never code) to this public repository and publishes them from their
`raw.githubusercontent.com` links.

## Commands

```
py -m datafied.pipeline due                       # which slot should run now
py -m datafied.pipeline audit                     # guardrails on every topic and format, no AI calls
py -m datafied.pipeline preview <topic> <format>  # render one post to output/preview/, no AI calls
py -m datafied.pipeline prepare <date> <slot>     # build, check and review a post
py -m datafied.pipeline publish <date> <slot>     # publish it (needs IG_ACCESS_TOKEN, IG_USER_ID, PUBLIC_BASE_URL)
```

## Secrets

The Census key is free: https://api.census.gov/data/key_signup.html. Without it, US state topics are skipped.

Kept outside the repository in `%USERPROFILE%\.datafied\secrets.json`:

```json
{ "IG_ACCESS_TOKEN": "...", "IG_USER_ID": "...", "CENSUS_API_KEY": "..." }
```

The token is a system-user token from the Datafied business portfolio (system user `datafied-publisher`,
assigned the app and @thedatafied). It does not expire; revoke it in Business settings > System users
if it ever leaks. Logs are in `logs/` (not committed).

## Credits

Data: World Bank, IMF World Economic Outlook, WHO Global Health Observatory, CDC BRFSS, US Census Bureau ACS,
Epoch AI (CC BY), METR, Our World in Data (and the agencies it credits). Country shapes: Natural
Earth (public domain). US state shapes: us-atlas (ISC), from Census Bureau boundaries. Flags: flag-icons (MIT). Charts: d3 (ISC). Font: Inter (OFL).

## Adding a topic

Add a `Topic` to `datafied/topics.py` (and its noun to `CHANGE_NOUNS` if it has a long-run trend), or a `Story`
to `datafied/stories.py`, write its "Behind the numbers" text in `datafied/context_more.py`, then run `audit` to
confirm it passes.
