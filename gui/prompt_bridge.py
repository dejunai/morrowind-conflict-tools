r"""prompt_bridge.py - detect interactive CLI prompts and extract quick-answer choices for the GUI.

Primary protocol (deterministic, aligned with the CLI tools):
  A child process running with CONFLICT_TOOLS_GUI=1 prefixes interactive prompts with:
      [[GUI_PROMPT]] Apply 3 moves? [y/N] 

Fallback (for standalone .py runs or unpatched tools):
  If stdout ends with an incomplete line (no trailing newline) that stays idle for ~0.3 s and matches
  a common interactive prompt pattern ([y/N], [Y/n], [y/n], "> ", "Type yes:", "? ", etc.), surface
  that trailing text as a prompt too.
"""
import re

import run_summary

PROMPT_MARKER = "[[GUI_PROMPT]] "
_MARKER_RE = re.compile(r"(?:^|[\r\n])\[\[GUI_PROMPT\]\] ?")
_LINE_MARKER_RE = re.compile(r"(?m)^\[\[GUI_PROMPT\]\] ?")

FALLBACK_IDLE_S = 0.30

_YN_RE = re.compile(r"\[\s*[yY]\s*/\s*[nN]\s*\]|\[\s*[nN]\s*/\s*[yY]\s*\]")
_BRACKET_CHOICE_RE = re.compile(r"\[([A-Za-z0-9])\]\s*([^\[,\n;|]+)")
_SLASH_CHOICE_RE = re.compile(r"\[([A-Za-z0-9](?:/[A-Za-z0-9])+)\]")

_FALLBACK_END_RE = re.compile(
    r"(?:"
    r"\[\s*[yY]\s*/\s*[nN]\s*\]\s*[:?]?\s*$"
    r"|\[\s*[nN]\s*/\s*[yY]\s*\]\s*[:?]?\s*$"
    r"|\[[A-Za-z0-9](?:/[A-Za-z0-9])+\]\s*[:?]?\s*$"
    r"|>\s*$"
    r"|\?\s*$"
    r")"
)
_FALLBACK_KEYWORD_RE = re.compile(
    r"(?i)(?:"
    r"\btype\s+['\"]?yes['\"]?\s*:"
    r"|\bpress\s+enter\b"
    r"|\b(?:choice|choose|select|enter|answer|pick|confirm)\b[^:\n]{0,40}:\s*$"
    r")"
)


def strip_prompt_markers(text):
    """Remove [[GUI_PROMPT]] prefixes from text for logs and summaries."""
    if "[[GUI_PROMPT]]" not in text:
        return text
    text = text.replace("\r[[GUI_PROMPT]] ", "\r").replace("\r[[GUI_PROMPT]]", "\r")
    return _LINE_MARKER_RE.sub("", text)


def looks_like_prompt(line):
    """True when an idle trailing line without a newline looks like an interactive prompt."""
    s = line.strip()
    if not s or len(s) > 240:
        return False
    # Ignore URLs ending in ? or lone progress ratios like 12/340
    if "://" in s and s.endswith("?"):
        return False
    if _FALLBACK_END_RE.search(line):
        if s.endswith("?") and len(s) < 3:
            return False
        return True
    if _FALLBACK_KEYWORD_RE.search(line):
        return True
    return False


def _clean_label(text):
    s = text.strip().rstrip(".,;:?)")
    s = re.sub(r"\s+", " ", s)
    if len(s) > 26:
        s = s[:25].rstrip() + "..."
    return s


def parse_choices(question, context_lines=()):
    """Extract [(button_label, value_to_send), ...] from a prompt question and optional context lines."""
    if _YN_RE.search(question):
        return [("Yes", "y"), ("No", "n")]

    for source in (question, "\n".join(context_lines[-6:])):
        if not source:
            continue
        found = []
        seen = set()
        for key, desc in _BRACKET_CHOICE_RE.findall(source):
            low = key.lower()
            if low in seen:
                continue
            label = _clean_label(desc)
            if not label:
                continue
            seen.add(low)
            found.append((f"[{key}] {label}", key))
        if len(found) >= 2:
            return found

    m = _SLASH_CHOICE_RE.search(question)
    if m:
        parts = m.group(1).split("/")
        if len(parts) >= 2:
            return [(p.upper() if p.isalpha() else p, p.lower() if p.isalpha() else p) for p in parts]

    return []


def extract_context(before_text, max_lines=2):
    """Up to max_lines of immediate, plain (non-noisy) lines right before a prompt."""
    if not before_text:
        return []
    cleaned = strip_prompt_markers(before_text).replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for line in reversed(cleaned.splitlines()):
        s = line.strip()
        if not s:
            if out:
                break
            continue
        if run_summary.is_plain(s):
            out.append(s)
            if len(out) >= max_lines:
                break
    out.reverse()
    return out


def detect_prompt(child_text, cursor, idle_seconds, finished=False, fallback_idle=FALLBACK_IDLE_S):
    """Inspect child_text[cursor:] for a pending interactive prompt.

    Returns {"question": str, "context": [str], "choices": [(label, value)], "kind": "marker"|"fallback", "end": int}
    or None if no prompt is pending.
    """
    if finished or cursor >= len(child_text):
        return None
    unseen = child_text[cursor:]

    # 1. Deterministic [[GUI_PROMPT]] marker
    matches = list(_MARKER_RE.finditer(unseen))
    if matches:
        last = matches[-1]
        after = unseen[last.end():]
        # Prompt must be the last non-empty line in unseen (with or without a trailing newline)
        lines = after.replace("\r\n", "\n").split("\n")
        question = lines[0].strip()
        trailing_nonempty = any(ln.strip() for ln in lines[1:])
        if question and not trailing_nonempty:
            before = child_text[:cursor + last.start()]
            context = extract_context(before)
            choices = parse_choices(question, context)
            return {
                "question": question,
                "context": context,
                "choices": choices,
                "kind": "marker",
                "end": len(child_text),
            }

    # 2. Fallback: incomplete trailing line (no newline) that has stayed idle
    if idle_seconds >= fallback_idle and not unseen.endswith("\n"):
        trailing = unseen.rsplit("\n", 1)[-1].rsplit("\r", 1)[-1]
        if trailing.strip() and looks_like_prompt(trailing):
            before = child_text[:len(child_text) - len(trailing)]
            context = extract_context(before)
            question = trailing.strip()
            choices = parse_choices(question, context)
            return {
                "question": question,
                "context": context,
                "choices": choices,
                "kind": "fallback",
                "end": len(child_text),
            }

    return None
