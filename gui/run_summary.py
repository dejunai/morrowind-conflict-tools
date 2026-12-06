r"""run_summary.py - what the GUI tells the user after a run, in plain words.

summarize() reads a tool's finished output and gives a short headline, what happened, and what to do next. It keeps
only what the user can act on: counts, names of plugins and mods, and a few plain problem lines. Raw patch text,
codes and paths stay in the output the "Show details" button opens. It never decides anything for a tool: the
counts come from lines the tools print themselves.

find_progress() reads an "N of M" (or N/M) counter from the tail of a running tool's output.
"""
import re

PATIENT = "Working - please be patient, this can take a few minutes."
DETAILS_HINT = "Click Show details for the full output."

_COUNT = re.compile(r"(?<![\w./\\:-])(\d[\d,]*)\s*(?:/|of)\s*(\d[\d,]*)(?![\w./\\-])")
_ROW = re.compile(r"^\s{2}([A-Za-z][^:\n]*?):\s+([\d,]+)\s*$")
_FOUND = re.compile(r"^Found ((?:\d+ [A-Z]+(?:, )?)+)\.\s*$", re.M)
_PROBLEM = re.compile(r"^(REFUSED|ERROR|Error|error:|WARNING|Warning)\b")


def find_progress(text):
    """(done, total) from the last "N of M" / "N/M" in the end of `text`, else None. A tool redraws its counter
    with carriage returns, so those count as line breaks."""
    for line in reversed(text[-4000:].replace("\r", "\n").splitlines()):
        found = _COUNT.findall(line)
        for a, b in reversed(found):
            n, m = int(a.replace(",", "")), int(b.replace(",", ""))
            if 0 <= n <= m and m > 1:
                return n, m
    return None


def is_plain(line):
    """True for a line fit for the main view: no path, hex code, patch or diff text, and not long."""
    s = line.strip()
    if not s or len(s) > 160:
        return False
    if re.search(r"[A-Za-z]:\\|\\\\|\\\w|/\w+/\w|0x[0-9A-Fa-f]+|\b[0-9A-Fa-f]{8,}\b", s):
        return False
    return not s.startswith(("@@", "+++", "---", "+ ", "- ", "Traceback", "File \""))


def _plural(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def counts_found(text):
    """{'ERROR': 3, 'WARN': 12, 'INFO': 0} from the checker's "Found ..." line, else {}."""
    m = _FOUND.search(text)
    if not m:
        return {}
    return {sev: int(n) for n, sev in re.findall(r"(\d+) ([A-Z]+)", m.group(1))}


def plugin_errors(text):
    """[(plugin, errors)] worst first, from the checker's "=== plugin ===" sections."""
    out, name = {}, None
    for line in text.splitlines():
        m = re.match(r"^=== (.+) ===\s*$", line)
        if m:
            name = m.group(1)
        elif name and re.match(r"^\s{4}ERROR\b", line):
            out[name] = out.get(name, 0) + 1
    return sorted(((n, c) for n, c in out.items() if is_plain(n)), key=lambda x: (-x[1], x[0].lower()))


def summary_rows(text):
    """[(label, count)] from the tidy tools' "... summary (plan|done):" block, zero rows left out."""
    rows, inside = [], False
    for line in text.splitlines():
        if re.search(r"summary \((?:plan|done)\):\s*$", line):
            inside, rows = True, []
        elif inside:
            m = _ROW.match(line)
            if not m:
                inside = False
                continue
            n = int(m.group(2).replace(",", ""))
            if n:
                rows.append((m.group(1), n))
    return rows


def problem_lines(text, limit=3):
    seen, out = set(), []
    for line in text.replace("\r", "\n").splitlines():
        if _PROBLEM.match(line) and is_plain(line) and line.strip() not in seen:
            seen.add(line.strip())
            out.append(line.strip())
    return out[:limit]


def summarize(tool, preview, rc, text):
    """(headline, [lines], level) for a finished run. `preview` is True when nothing was meant to change; `rc` the
    tool's exit code (None: the window didn't see it); level is "ok", "attention" or "problem"."""
    counts, rows, problems = counts_found(text), summary_rows(text), problem_lines(text)
    errors = counts.get("ERROR", 0)
    lines = []
    if rc is not None and rc >= 2:
        level, head = "problem", "This stopped before it finished."
        lines += problems or []
        lines.append("Nothing more was done after the problem." if not preview else "Nothing was changed.")
        return head, lines + [DETAILS_HINT], level
    for label, n in rows:
        lines.append(f"{label}: {n:,}")
    if counts:
        lines.append(_plural(errors, "error") + ", " + _plural(counts.get("WARN", 0), "warning") + " found.")
        worst = plugin_errors(text)
        for name, n in worst[:5]:
            lines.append(f"  {name}: {_plural(n, 'error')}")
        if len(worst) > 5:
            lines.append(f"  ...and {len(worst) - 5} more plugin(s) with errors.")
    lines += [p for p in problems if p not in lines]
    needs_work = bool(rows) or errors > 0
    if preview:
        head = "Preview finished. Nothing was changed." if (rc in (0, None) or counts) else \
            "Preview finished with things that need attention. Nothing was changed."
        if tool == "mwdialog_check":
            lines.append("Next: use Make changes > Fix and Patch to repair them. It shows the plan and asks first."
                         if errors else "Nothing needs fixing.")
        elif tool == "vortex_tidy":
            lines.append("Next: read the plan, then use Make changes > Apply Tidy Plan." if needs_work
                         else "Nothing to tidy.")
        else:
            lines.append("Next: if the plan looks right, tick Apply and run again.")
    else:
        head = "Finished." if rc in (0, None) else "Finished, but some things need your attention."
        if tool == "vortex_tidy":
            lines.append("Next: Deploy in Vortex so the game sees the changes.")
        elif rc in (0, None):
            lines.append("Next: start the game to try it. Undo is under Make changes if you want to go back.")
    level = "attention" if (rc == 1 or errors) else "ok"
    return head, lines + [DETAILS_HINT], level
