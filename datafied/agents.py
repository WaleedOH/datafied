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


def choose_topic(candidates, previous_theme):
    """candidates: [{"id", "title", "theme", "days_since_posted", "preview"}]. Returns (id, reason)."""
    schema = {
        "type": "object",
        "properties": {"topic_id": {"type": "string"}, "reason": {"type": "string"}},
        "required": ["topic_id", "reason"],
        "additionalProperties": False,
    }
    instructions = ("You are the editor of Datafied, an Instagram page that publishes one data ranking a day. "
                    "Choose the candidate most likely to interest a general international audience today: "
                    "clear, surprising or relatable rankings beat technical ones. Keep the feed varied: "
                    "avoid the theme of the previous post. Prefer topics not posted recently. "
                    "Answer with one candidate id and a one-sentence reason.")
    content = f"Previous post's theme: {previous_theme}\n\nCandidates:\n{json.dumps(candidates, indent=1)}"
    result = _ask(instructions, content, schema)
    ids = {c["id"] for c in candidates}
    if result["topic_id"] not in ids:
        raise AgentError(f"Editor chose unknown topic {result['topic_id']!r}")
    return result["topic_id"], result["reason"]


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

Structure:
1. One line restating the question on the cover.
2. Two or three short sentences with the key facts: the #1 country, the world figure if given (call it exactly
   what its label says: a "World total" is not an average), the lowest country.
3. One short line inviting comments, e.g. asking where the reader's country ranks.
Do not write a source line; it is added automatically.

Numbers: use only numbers that appear in the fact sheet, written exactly as formatted there.
Do not compute differences, ratios, or percentages of your own. Do not round.

Hashtags: 4 to 6, lowercase, relevant, no '#' prefix in the list."""
    content = "Fact sheet:\n" + json.dumps(facts, indent=1)
    if feedback:
        content += "\n\nYour previous draft failed these checks. Fix every one:\n- " + "\n- ".join(feedback)
    result = _ask(instructions, content, schema)
    return result["caption"].strip(), [h.strip().lstrip("#").lower() for h in result["hashtags"] if h.strip()]


def review(slide_paths, facts, caption):
    """Independent final check. Returns (approved, [issues])."""
    schema = {
        "type": "object",
        "properties": {
            "slide2_first_row": {"type": "string"},
            "slide3_last_row": {"type": "string"},
            "approved": {"type": "boolean"},
            "issues": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["slide2_first_row", "slide3_last_row", "approved", "issues"],
        "additionalProperties": False,
    }
    instructions = """You are the final fact-checker for Datafied, an Instagram data page. Nothing is published unless you approve it.

First open every slide image listed below with the Read tool and look at it carefully.
Then compare the slides and caption against the fact sheet, which is the ground truth. Reject the post if any of these is true:
- any number, country name, rank, year or unit on a slide or in the caption differs from the fact sheet
- a unit label contradicts the measure (e.g. "US$" shown for a value the fact sheet gives in international $)
- the ranking order on a slide is wrong, or a bar length clearly contradicts its value
- a headline or caption claims more than the data shows, or implies a cause the data does not show
- text is cut off, overlaps, or is unreadable
- the source is missing or wrong
- the tone is sensational, mocking, or insensitive toward any country or group
- the caption reads like generic AI marketing copy

Also copy, exactly as printed on the images, the first row of slide 2 and the last row of slide 3
(country name and value), into slide2_first_row and slide3_last_row.

Approve only when there are no issues. List each issue concretely. If approved, issues must be empty."""
    files = "\n".join(f"Slide {i}: {p.name}" for i, p in enumerate(slide_paths, 1))
    content = f"{files}\n\nFact sheet:\n{json.dumps(facts, indent=1)}\n\nCaption:\n{caption}"
    result = _ask(instructions, content, schema, read_dir=slide_paths[0].parent)
    issues = list(result["issues"])
    # Proof the reviewer really read the images: what it transcribed must match the data.
    first, last = facts["highest_10"][0], facts["lowest_5"][-1]
    for field, row in (("slide2_first_row", first), ("slide3_last_row", last)):
        seen = result[field].replace(" ", "")
        if row["country"].replace(" ", "") not in seen or row["value"].replace(" ", "") not in seen:
            issues.append(f"Reviewer transcription mismatch for {field}: saw {result[field]!r}, "
                          f"expected {row['country']} {row['value']}")
    return result["approved"] and not issues, issues
