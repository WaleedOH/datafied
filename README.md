# Datafied

Automated Instagram page (@thedatafied) that publishes one data ranking a day from public sources.

## How a day runs

1. **Candidates**: today's theme (Mon Money, Tue People, Wed Education, Thu Health, Fri Technology,
   Sat Planet, Sun Society) first, skipping topics published in the last 45 days.
2. **Data guardrails** (code, no AI) on every candidate:
   - source integrity: at least 80 countries, data at most 4 years old, values inside the topic's plausible range
   - history: no implausible year-over-year jump for any country shown
   - second source: shown values must agree with Our World in Data where it covers the topic
3. **Editor agent** picks the most interesting topic among those that passed.
4. **Slides** are rendered by code straight from the dataset. No AI touches a number on a slide.
5. **Writer agent** drafts the caption from a fixed fact sheet. Code then checks that every number in
   the caption exists in the data, and enforces the style rules (banned phrases, at most one emoji,
   3-6 hashtags, no exclamation marks). Two rewrites are allowed, then a fixed template is used.
6. **Reviewer agent** independently inspects the finished slides and caption against the fact sheet.
   Nothing is published without its approval.
7. If a topic fails anywhere, the next one is tried (up to 3). If none passes, nothing is posted and the
   GitHub Actions run fails, which sends an email.

Every run saves the slides, caption, data snapshot and a full check report to `output/<date>/`.

## Where it runs

On the owner's always-on Windows PC. Windows Task Scheduler (task "Datafied posts", set up by
`register_task.ps1`) starts `run_daily.ps1` at 09:00 and 21:00 and at every logon. The script asks
`pipeline due` which slot is due; a slot missed during a restart still posts if it is at most 4 hours late,
so the two posts stay roughly 12 hours apart. Topics are not tied to weekdays: the editor picks from
candidates not posted in 30 days, avoiding the previous post's theme. The agents run through Claude Code in headless mode (`claude -p`),
using the signed-in Claude account, so no API key is needed. Charts are drawn by code (`slides.py`)
and rendered to images with the Edge browser already on the PC.

Instagram only accepts images by public URL, so the script pushes each day's slides to this public
repository and publishes them from their `raw.githubusercontent.com` links.

## Commands

```
py -m datafied.pipeline audit      # data guardrails on every topic, no AI calls
py -m datafied.pipeline prepare    # build, check and review today's post
py -m datafied.pipeline publish    # publish it (needs IG_ACCESS_TOKEN, IG_USER_ID, PUBLIC_BASE_URL)
```

## Secrets

Kept outside the repository in `%USERPROFILE%\.datafied\secrets.json`:

```json
{ "IG_ACCESS_TOKEN": "...", "IG_USER_ID": "..." }
```

The token is a system-user token from the Datafied business portfolio (system user `datafied-publisher`,
assigned the app and @thedatafied). It does not expire; revoke it in Business settings > System users
if it ever leaks. Logs are in `logs/` (not committed).

## Adding a topic

Add a `Topic` to `datafied/topics.py`, then run `audit` to confirm it passes.
