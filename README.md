# Datafied

Automated Instagram page (@thedatafied) that publishes three data visuals a day from public sources.

## How a post is made

1. **Candidates**: up to 8 topics not posted in the last 30 days, mixed themes, avoiding the previous post's theme.
2. **Data guardrails** (code, no AI) on every candidate:
   - source integrity: at least 80 countries, data at most 4 years old, values inside the topic's plausible range
   - history: no implausible year-over-year jump for any country shown
   - second source: shown values must agree with Our World in Data where it covers the topic
   - each format's own checks (map coverage, a 2000 baseline for "change", group figures for regions, ...)
3. **Editor agent** picks the topic and the format that tells its story best, from the formats its data supports.
   Formats (see `datafied/formats.py`): ranking, map, change since 2000, regions, income groups,
   distribution, the 10 most populous countries.
4. **Slides** are rendered by code straight from the dataset. No AI touches a number on a slide.
5. **Writer agent** drafts the caption from the format's fact sheet. Code then checks that every number in
   the caption appears in the fact sheet, and enforces the style rules (banned phrases, at most one emoji,
   3-6 hashtags, no exclamation marks). Two rewrites are allowed, then a fixed template is used.
6. **Reviewer agent** independently inspects the finished slides and caption against the fact sheet, and
   must transcribe the cover card correctly as proof it read the images. Nothing is published without it.
7. If a post fails anywhere, the next candidate is tried (up to 3). If none passes, nothing is posted for that slot.

Every run saves the slides, caption, data snapshot and a full check report to `output/<date>-<slot>/`.

## Where it runs

On the owner's always-on Windows PC. Windows Task Scheduler (task "Datafied posts", set up by
`register_task.ps1`) starts `run_daily.ps1` at 08:15, 11:15 and 17:15 and at every logon. Posts go out at
09:00, 12:00 and 18:00 (the strongest slots in Buffer's 2026 study): preparation takes about 40 minutes and
the publisher waits for the exact time. `pipeline due` decides which slot is due; one missed during a restart
still posts if it is at most 2 hours late.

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

Kept outside the repository in `%USERPROFILE%\.datafied\secrets.json`:

```json
{ "IG_ACCESS_TOKEN": "...", "IG_USER_ID": "..." }
```

The token is a system-user token from the Datafied business portfolio (system user `datafied-publisher`,
assigned the app and @thedatafied). It does not expire; revoke it in Business settings > System users
if it ever leaks. Logs are in `logs/` (not committed).

## Credits

Country shapes: Natural Earth (public domain). Flags: flag-icons (MIT). Charts: d3 (ISC). Font: Inter (OFL).

## Adding a topic

Add a `Topic` to `datafied/topics.py` (and its noun to `CHANGE_NOUNS` if it has a long-run trend), then run
`audit` to confirm it passes.
