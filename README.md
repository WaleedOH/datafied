# Datafied

Automated Instagram page (@thedatafied) that publishes data visuals from public sources at the times listed in
`data/schedule.json` (3 a day for now). About 7 in 10 posts are about AI; of the others, about 1 in 4 is about the
United States. Half of the posts are animated Reels, half are carousels.

## How a post is made

1. **AI or general, Reel or carousel**: each post becomes whatever is furthest below its target share over the
   last 10 posts (70% AI, 50% Reels).
   **US or world** (general posts): if fewer than 25% of the last 10 general posts were about the US, this post is a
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

## Pausing

If Instagram blocks an action ("action is blocked", which happens when a new account posts too often), the
publisher writes `data/paused.json` and nothing is attempted for 48 hours. Delete that file to resume sooner.
Raise the number of posts a day gradually by adding times to `data/schedule.json`, then run `register_task.ps1`.

## AI capability posts

`datafied/stories_ai.py` reads Epoch AI's Benchmarking Hub: raw benchmark results (never the hub's rescaled
table), model metadata and the Epoch Capabilities Index. Formats: leaderboards, race lines (`race`), record steps
(`records`), a models-by-skills `heatmap`, a `scatter` of every model and a `donut`. Charts are drawn once in
`datafied/charts.py` and animated for Reels by `motion.py`. A leaderboard where more than 3 models tie at the top
is not posted (the test no longer separates them).

## Music

Reels use a licensed track from `brand/music/<mood>/` when one is there (see the README in that folder), otherwise
music composed by code. Timed sound effects are added either way.
