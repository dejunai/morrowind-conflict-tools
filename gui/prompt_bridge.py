r"""prompt_bridge.py - detect interactive CLI prompts, parse incremental output, and extract quick-answer choices.

Primary protocol (deterministic, aligned with the CLI tools):
  A child process running with CONFLICT_TOOLS_GUI=1 prefixes interactive prompts with:
      [[GUI_PROMPT]] Apply 3 moves? [y/N] 
  and emits a structured JSON completion record:
      [[GUI_RESULT]] {"tool": "...", "status": "completed_ok", ...}

Fallback (for standalone .py runs or unpatched tools):
  If stdout ends with an incomplete line (no trailing newline) that stays idle for ~0.3 s and matches
  a common interactive prompt pattern ([y/N], [Y/n], [y/n], "> ", "Type yes:", "? ", etc.), surface
  that trailing text as a prompt too.
"""
from collections import deque
import re

import run_summary

PROMPT_MARKER = "[[GUI_PROMPT]] "
RESULT_MARKER = run_summary.RESULT_MARKER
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


def strip_protocol_markers(text):
    """Remove [[GUI_PROMPT]] prefixes and [[GUI_RESULT]] lines from text for visible logs."""
    return run_summary.strip_gui_result_lines(strip_prompt_markers(text))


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


_LETTER_GROUP_RE = re.compile(r"\[\s*([A-Za-z](?:\s*/\s*[A-Za-z])+)\s*\]")


def default_choice(question):
    """The answer a plain Enter gives, by the console convention of one capital letter ([y/N] -> "n", [Y/n] -> "y",
    [a/B/c] -> "b"); None when the question shows no single default ([y/n], [Y/N], numbered choices)."""
    groups = _LETTER_GROUP_RE.findall(question or "")
    if not groups:
        return None
    letters = [p.strip() for p in groups[-1].split("/")]
    upper = [p for p in letters if p.isupper()]
    return upper[0].lower() if len(upper) == 1 and len(letters) > 1 else None


def extract_context(before_text, max_lines=2):
    """Up to max_lines of immediate, plain (non-noisy) lines right before a prompt."""
    if not before_text:
        return []
    cleaned = strip_protocol_markers(before_text).replace("\r\n", "\n").replace("\r", "\n")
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


def _strip_single_prompt_prefix(line):
    if line.startswith("[[GUI_PROMPT]] "):
        return line[len("[[GUI_PROMPT]] "):], True
    if line.startswith("[[GUI_PROMPT]]"):
        return line[len("[[GUI_PROMPT]]"):], True
    return line, False


class IncrementalOutputStream:
    """Incrementally parses child output chunks in O(new_chunk) time without re-joining full history.

    Tracks:
    - clean display chunks and an append-only delta queue for live Tk Text updates
    - the latest [[GUI_PROMPT]] or idle fallback prompt + bounded plain context ring
    - the latest valid [[GUI_RESULT]] JSON record (stripped from visible display)
    - the latest (done, total) progress counter
    """

    def __init__(self):
        self._pending = ""
        self._clean_chunks = []
        self._delta_chunks = []
        self._context_ring = deque(maxlen=6)
        self._marker_prompt = None
        self._gui_result = None
        self._progress = None
        self._total_chars = 0
        self._prompt_cleared_at = 0
        self._finished = False

    def _push_context(self, line):
        for seg in line.split("\r"):
            s = seg.strip()
            if not s:
                self._context_ring.clear()
            elif run_summary.is_plain(s):
                self._context_ring.append(s)

    def _recent_context(self, max_lines=2):
        return list(self._context_ring)[-max_lines:]

    def _emit_display(self, text):
        if text:
            self._clean_chunks.append(text)
            self._delta_chunks.append(text)

    def _consume_complete_line(self, line):
        if line.lstrip().startswith(RESULT_MARKER):
            rec = run_summary.parse_gui_result_line(line)
            if rec is not None:
                self._gui_result = rec
            return

        # Handle carriage-return redrawn lines that end with a [[GUI_PROMPT]] marker
        tail = line.rsplit("\r", 1)[-1]
        clean_tail, is_marker = _strip_single_prompt_prefix(tail)
        if is_marker:
            q = clean_tail.strip()
            if q:
                ctx = self._recent_context()
                self._marker_prompt = {
                    "question": q,
                    "context": ctx,
                    "choices": parse_choices(q, list(self._context_ring)),
                    "kind": "marker",
                    "end": self._total_chars,
                }
            self._emit_display(strip_prompt_markers(line) + "\n")
            return

        if line.strip():
            self._marker_prompt = None
            prog = run_summary.find_progress(line)
            if prog is not None:
                self._progress = prog
        self._push_context(line)
        self._emit_display(line + "\n")

    def feed(self, chunk):
        """Feed one newly arrived decoded chunk from the child process."""
        if not chunk:
            return
        normalized = chunk.replace("\r\n", "\n")
        self._total_chars += len(normalized)
        buf = self._pending + normalized
        if "\n" in buf:
            lines = buf.split("\n")
            self._pending = lines.pop()
            for line in lines:
                self._consume_complete_line(line)
        else:
            self._pending = buf

        # Inspect only the small unfinished trailing line for immediate marker prompt / progress
        if self._pending:
            tail = self._pending.rsplit("\r", 1)[-1]
            clean_tail, is_marker = _strip_single_prompt_prefix(tail)
            if is_marker:
                q = clean_tail.strip()
                if q:
                    ctx = self._recent_context()
                    self._marker_prompt = {
                        "question": q,
                        "context": ctx,
                        "choices": parse_choices(q, list(self._context_ring)),
                        "kind": "marker",
                        "end": self._total_chars,
                    }
            else:
                if tail.strip():
                    self._marker_prompt = None
                prog = run_summary.find_progress(self._pending)
                if prog is not None:
                    self._progress = prog

    def pending_prompt(self, idle_seconds, fallback_idle=FALLBACK_IDLE_S):
        """Return pending prompt dict in O(1) time without scanning earlier output, else None."""
        if self._finished:
            return None
        if self._marker_prompt is not None and self._marker_prompt["end"] > self._prompt_cleared_at:
            return self._marker_prompt
        if idle_seconds >= fallback_idle and self._pending and self._total_chars > self._prompt_cleared_at:
            if self._pending.lstrip().startswith(RESULT_MARKER):
                return None
            trailing = self._pending.rsplit("\r", 1)[-1]
            if trailing.strip() and looks_like_prompt(trailing):
                q = trailing.strip()
                ctx = self._recent_context()
                return {
                    "question": q,
                    "context": ctx,
                    "choices": parse_choices(q, list(self._context_ring)),
                    "kind": "fallback",
                    "end": self._total_chars,
                }
        return None

    def record_answer(self, answer):
        """Record the user's answer in the visible log and advance past the current prompt."""
        self._marker_prompt = None
        self._prompt_cleared_at = self._total_chars
        if self._pending:
            if self._pending.lstrip().startswith(RESULT_MARKER):
                rec = run_summary.parse_gui_result_line(self._pending)
                if rec is not None:
                    self._gui_result = rec
                self._pending = ""
                self._emit_display(f"> {answer}\n")
                return
            clean = strip_prompt_markers(self._pending)
            self._pending = ""
            self._emit_display(f"{clean}{answer}\n")
        else:
            self._emit_display(f"> {answer}\n")

    def finish(self):
        """Flush any unfinished trailing line when the child process exits."""
        self._finished = True
        self._marker_prompt = None
        if self._pending:
            tail = self._pending
            self._pending = ""
            if tail.lstrip().startswith(RESULT_MARKER):
                rec = run_summary.parse_gui_result_line(tail)
                if rec is not None:
                    self._gui_result = rec
            else:
                self._emit_display(strip_prompt_markers(tail))

    def drain_display(self):
        """Return only newly arrived clean text since the last drain_display() call."""
        if not self._delta_chunks:
            return ""
        out = "".join(self._delta_chunks)
        self._delta_chunks.clear()
        return out

    def full_text(self):
        """Return the full clean text accumulated so far (excluding [[GUI_RESULT]] lines and prompt markers)."""
        base = "".join(self._clean_chunks)
        if self._pending and not self._pending.lstrip().startswith(RESULT_MARKER):
            return base + strip_prompt_markers(self._pending)
        return base

    def snapshot_and_clear_delta(self):
        """Return full_text() and clear pending deltas (used when opening Details mid-run)."""
        self._delta_chunks.clear()
        return self.full_text()

    @property
    def gui_result(self):
        return self._gui_result

    @property
    def progress(self):
        return self._progress
