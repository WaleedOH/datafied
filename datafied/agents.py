"""Claude-powered agents, run through Claude Code in headless mode (`claude -p`) on this PC.
No API key: they use the Claude account Claude Code is signed in with.

None of them supplies data: every number comes from the dataset built in code.

editor     picks today's topic from candidates that already passed the data checks
writer     drafts the caption from a fixed fact sheet
reviewer   independently inspects the rendered slides and caption (guardrail layer 6)
"""

import json
import os
import shutil
import subprocess
from functools import cache
from pathlib import Path

MODEL = "claude-opus-5-5"
TIMEOUT = 900  # seconds per agent call

VOICE = """Voice: a professional data publication. Plain, specific, neutral.
- State facts. No hype, no filler, no rhetorical setups, no exclamation marks, no em dashes.
- Never use: delve, fascinating, intriguing, unveil, unlock, journey, landscape, tapestry, testament,
  realm, embark, navigate, game-changer, deep dive, "let's explore", "in today's world", "it's worth noting",
  interestingly, remarkably, shocking, stunning, eye-opening, crucial, pivotal, boasts, showcases, vibrant.
- At most one emoji, and only if it adds meaning. Usually none.
- Do not moralize or speculate about causes the data does not show."""


class AgentError(RuntimeError):
    pass


@cache
def claude_bin():
    """CLAUDE_BIN, else `claude` on PATH, else the newest copy bundled with the VS Code extension."""
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    if shutil.which("claude"):
        return shutil.which("claude")
    bundled = sorted(Path.home().glob(".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude.exe"),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    if bundled:
        return str(bundled[0])
    raise AgentError("Claude Code not found; set CLAUDE_BIN")


def _ask(instructions, content, schema, read_dir=None):
    """One headless Claude Code run with no tools (or only Read, inside read_dir). Returns the validated JSON."""
    tools = "Read" if read_dir else ""
    cmd = [claude_bin(), "-p", "--model", MODEL, "--output-format", "json", "--json-schema", json.dumps(schema),
           "--tools", tools, "--no-session-persistence"]
    if read_dir:
        cmd += ["--allowedTools", "Read"]
    proc = subprocess.run(cmd, input=f"{instructions}\n\n{content}", cwd=read_dir or Path.home(),
                          capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT)
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise AgentError(f"Claude Code exited {proc.returncode}: {(proc.stderr or proc.stdout)[:500]}") from None
    if result.get("is_error") or result.get("subtype") != "success":
        raise AgentError(f"Claude Code run failed: {result.get('subtype')} {str(result.get('result'))[:300]}")
    if not isinstance(result.get("structured_output"), dict):
        raise AgentError("No structured output returned")
    return result["structured_output"]


def choose_post(candidates, previous_theme):
    """candidates: [{"id", "question", "measure", "theme", "days_since_posted", "highest", "lowest",
    "formats": {name: what it would show}}]. Returns (topic id, format, reason)."""
    schema = {
        "type": "object",
        "properties": {"topic_id": {"type": "string"}, "format": {"type": "string"}, "reason": {"type": "string"}},
        "required": ["topic_id", "format", "reason"],
        "additionalProperties": False,
    }
    instructions = """You are the editor of Datafied, an Instagram page that publishes data visuals about the world and about AI.
Pick one topic and the one format that tells its story best.

Topic: choose what will interest a general international audience: clear, surprising or relatable beats technical.
Keep the feed varied: avoid the theme of the previous post, and prefer topics not posted recently.

Format: choose by what the data actually shows, not by rotation. Each topic lists only the formats its data supports,
with a summary of what each would show. Guidance:
- map: when the story is geographic (clear clusters by continent or region)
- regions: when regions differ sharply and the regional contrast is the point
- income: when the gap between rich and poor countries is the point
- change: when the long-run trend since 2000 is the most striking thing
- distribution: when most countries bunch together, or a few outliers stand far apart
- giants: when the most populous countries (or states) tell a relatable story
- ranking: when the extremes and the order of countries (or states) are the story
- us_peers: when where the US stands among other rich democracies is the surprising part
- leaders: a top-10 list of named things (AI models, labs, supercomputers, regions); the only format for those stories
- trend: a line over time; the only format for long-run history and AI growth stories
- race, records, heatmap, scatter, donut: AI capability stories, each with its own chart (lines racing over time,
  record-breaking steps, models x skills grid, every model as a dot, a split between labs)
Vary the look of the feed: do not pick the same format as the previous post when a good alternative exists.

Some candidates are about US states (from the Census Bureau or the CDC); for them, map means a map of the US.
Some slots are reserved for AI posts: then every candidate is about AI; prefer fresh data ("data_as_of") and a
different "group" from the previous AI post (models, benchmarks, compute, money).
All candidates you see already match the US/world balance the page aims for.

Answer with one topic id, one of its listed formats, and a one-sentence reason."""
    content = f"Previous post's theme: {previous_theme}\n\nCandidates:\n{json.dumps(candidates, indent=1)}"
    result = _ask(instructions, content, schema)
    by_id = {c["id"]: c for c in candidates}
    if result["topic_id"] not in by_id:
        raise AgentError(f"Editor chose unknown topic {result['topic_id']!r}")
    if result["format"] not in by_id[result["topic_id"]]["formats"]:
        raise AgentError(f"Editor chose format {result['format']!r}, not available for {result['topic_id']}")
    return result["topic_id"], result["format"], result["reason"]


def write_caption(facts, feedback=None):
    """facts: the fact sheet dict. Returns caption text without hashtags, plus a hashtag list."""
    schema = {
        "type": "object",
        "properties": {
            "caption": {"type": "string"},
            "hashtags": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["caption", "hashtags"],
        "additionalProperties": False,
    }
    instructions = f"""You write Instagram captions for Datafied, a page that publishes data rankings.

{VOICE}

The fact sheet's "format" says what the post shows (a ranking, a world map, change since 2000, world regions,
income groups, the spread of all countries, the 10 most populous countries, the US next to its peers, a top-10
list of named items such as AI models ("leaders"), a line over time ("trend"), lines racing over time ("race"),
record-breaking steps ("records"), a models-by-skills grid ("heatmap"), every model as a dot ("scatter"), or a
split between labs ("donut")). Write for that format.
For AI posts, name models and labs exactly as the fact sheet writes them, and say what the benchmark or measure
tests in plain words; do not describe any model as better overall than the measure shows.

Structure:
1. One line restating the question on the cover ("question" in the fact sheet).
2. One plain sentence saying what the number measures, based on "what_it_measures", so a reader knows what
   the ranking is based on.
3. Two or three short sentences with the key facts the post shows, e.g. the leader and the lowest, the biggest
   change, or the gap between groups. If you mention the world figure, call it exactly what its label says:
   a "World total" is not an average.
4. One sentence on why places differ, based only on "why_it_varies". Do not add reasons of your own and do not
   apply them to a specific country unless the context names it.
5. One short line inviting comments, e.g. asking where the reader's country (or state) stands, or for AI and
   history posts, what surprised them or what they expect next.
Do not write a source line; it is added automatically.

Numbers: use only numbers that appear in the fact sheet, written exactly as formatted there.
Do not compute differences, ratios, or percentages of your own. Do not round.

Hashtags: 4 to 6, lowercase, relevant, no '#' prefix in the list."""
    content = "Fact sheet:\n" + json.dumps(facts, indent=1)
    if feedback:
        content += "\n\nYour previous draft failed these checks. Fix every one:\n- " + "\n- ".join(feedback)
    result = _ask(instructions, content, schema)
    return result["caption"].strip(), [h.strip().lstrip("#").lower() for h in result["hashtags"] if h.strip()]


def review(slide_paths, facts, caption, note=None):
    """Independent final check. Returns (approved, [issues]). note: extra context, e.g. that the images are
    stills from a Reel rather than carousel slides."""
    schema = {
        "type": "object",
        "properties": {
            "cover_card": {"type": "string"},
            "approved": {"type": "boolean"},
            "issues": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["cover_card", "approved", "issues"],
        "additionalProperties": False,
    }
    instructions = """You are the final fact-checker for Datafied, an Instagram data page. Nothing is published unless you approve it.

First open every slide image listed below with the Read tool and look at it carefully.
Then compare the slides and caption against the fact sheet, which is the ground truth. Reject the post if any of these is true:
- any number, country name, rank, year or unit on a slide or in the caption differs from the fact sheet
- a unit label contradicts the measure (e.g. "US$" shown for a value the fact sheet gives in international $)
- the order on a slide is wrong, or a bar length, dot position, map colour or legend clearly contradicts the values
- a chart could mislead: e.g. a map legend that does not match the colours, or a chart missing its scale or labels
- a headline or caption claims more than the data shows, or gives a cause that is not in "why_it_varies"
- the "Behind the numbers" slide or the caption contradicts what the slides show
- text is cut off, overlaps, or is unreadable
- the source is missing or wrong
- the tone is sensational, mocking, or insensitive toward any country or group
- the caption reads like generic AI marketing copy

Also copy, exactly as printed, the name and the big value on the highlight card of slide 1 into cover_card.

Approve only when there are no issues. List each issue concretely. If approved, issues must be empty."""
    files = "\n".join(f"Slide {i}: {p.name}" for i, p in enumerate(slide_paths, 1))
    content = f"{files}\n\nFact sheet:\n{json.dumps(facts, indent=1)}\n\nCaption:\n{caption}"
    if note:
        content = f"{note}\n\n{content}"
    result = _ask(instructions, content, schema, read_dir=slide_paths[0].parent)
    issues = list(result["issues"])
    # Proof the reviewer really read the images: what it transcribed must match the data.
    seen = result["cover_card"].replace(" ", "")
    expected = facts["cover"]
    if expected["country"].replace(" ", "") not in seen or expected["value"].replace(" ", "") not in seen:
        issues.append(f"Reviewer transcription mismatch: saw {result['cover_card']!r}, "
                      f"expected {expected['country']} {expected['value']}")
    return result["approved"] and not issues, issues
