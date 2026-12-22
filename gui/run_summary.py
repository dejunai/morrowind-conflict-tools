r"""run_summary.py - what the GUI tells the user after a run, in plain words.

summarize() reads a tool's finished output (and any structured [[GUI_RESULT]] {...} completion record) and gives a
short headline, what happened, and what to do next. It keeps only what the user can act on: counts, names of plugins
and mods, and a few plain problem lines. Raw patch text, codes and paths stay in the output the "Show details" button
opens. It never decides anything for a tool: the counts and status come from lines the tools print themselves.

find_progress() reads an "N of M" (or N/M) counter from the tail of a running tool's output.
"""
import json
import re

PATIENT = "Working - please be patient, this can take a few minutes."
DETAILS_HINT = "Click Show technical details for the full output."

RESULT_MARKER = "[[GUI_RESULT]]"
VALID_STATUSES = frozenset({
    "blocked",
    "cancelled",
    "incomplete",
    "failed",
    "completed_with_findings",
    "completed_ok",
})

_RESULT_LINE = re.compile(r"^\[\[GUI_RESULT\]\]\s*(\{.*\})\s*$")
_COUNT = re.compile(r"(?<![\w./\\:-])(\d[\d,]*)\s*(?:/|of)\s*(\d[\d,]*)(?![\w./\\-])")
_ROW = re.compile(r"^\s{2}([A-Za-z][^:\n]*?):\s+([\d,]+)\s*$")
_FOUND = re.compile(r"^Found ((?:\d+ [A-Z]+(?:, )?)+)\.\s*$", re.M)
_PROBLEM = re.compile(r"^(REFUSED|ERROR|Error|error:|WARNING|Warning)\b")
_LOCK_REFUSAL = re.compile(r"Another Morrowind tool or MWManager is still working on this game", re.I)
_INTERRUPTED_RECOVERY = re.compile(
    r"Nothing else was done this run:\s*run vortex_tidy again to plan",
    re.I,
)
_TIDY_PLAN_SUMMARY = re.compile(r"summary \(plan\):\s*$", re.M)
_TIDY_DONE_SUMMARY = re.compile(r"summary \(done\):\s*$", re.M)
_TIDY_NOTHING_TO_FIX = re.compile(r"^Nothing to fix\.\s*$", re.M)
_TIDY_APPLIED = re.compile(r"(?im)^(?:applied|moved|patched|repaired)\b|\bsummary \(done\):\s*$")
_GAME_RUNNING = re.compile(r"Morrowind(?:\.exe)? is (?:still )?running|close Morrowind|game is running", re.I)
_MISSING_GAME = re.compile(
    r"No Morrowind folder found|no [\"]?Data Files[\"]? (?:folder )?found|could not find (?:the )?(?:Morrowind|Data Files)"
    r"|Data Files (?:folder )?(?:was )?not found|is not a Morrowind",
    re.I,
)
_APPLY_ERROR = re.compile(r"\b(?:while|during) (?:applying|writing|saving)\b|could not (?:write|save|replace)\b", re.I)
_NO_PLUGINS = re.compile(r"\bno plugins found\b|\bno \.esp/\.esm files found\b", re.I)
_MISSING_EXE = re.compile(
    r"Morrowind\.exe(?:\s+(?:was\s+)?not\s+found|\s+is\s+missing)|\b--play:.*Morrowind\.exe.*not found",
    re.I,
)
_REPORT_ZIP = re.compile(r"([^\s\\/:*?\"<>|]+\.zip)\b", re.I)
_SPECIFIC_DETAIL = re.compile(
    r"\b(?:needs|missing master|not in Data Files|not in the load order|loads after|required master)\b",
    re.I,
)
_CONCRETE_ERROR = re.compile(
    r"\b(?:needs|missing|not found|not in Data Files|not in the load order|loads after|required master|"
    r"cannot|can't|could not|failed|invalid|permission denied|access is denied|no such file|refused|not starting)\b",
    re.I,
)
_NOISE_LINE = re.compile(
    r"^(?:={3,}|-{3,}|Traceback\b|File \"|During handling|The above exception|\(--play-anyway|\s*$)"
)

NOTHING_CHANGED = "Nothing was changed."
MAYBE_CHANGED = "Some files may have changed - review Show technical details or use Undo."
NEXT_RETRY = "Next: fix what the message below describes if you can, then try again."
NEXT_DETAILS = "Next: open Show technical details to see what went wrong, then try again."


def _changed_line(preview, changes_applied):
    """Whether anything changed, in plain words."""
    if preview or changes_applied is False:
        return NOTHING_CHANGED
    return MAYBE_CHANGED


def _is_missing_exe(clean_text, msg=None):
    return bool(_MISSING_EXE.search(clean_text or "") or (msg and _MISSING_EXE.search(msg)))


def _first_concrete_error(clean_text):
    """First plain, concrete error/problem line from tool output, skipping banners and tracebacks."""
    general = None
    fallback = None
    for raw in (clean_text or "").replace("\r", "\n").splitlines():
        s = raw.strip()
        if not s or _NOISE_LINE.match(s) or s.startswith(RESULT_MARKER):
            continue
        if s.startswith("--play:"):
            s = s[len("--play:"):].strip()
        if not is_plain(s):
            continue
        if _SPECIFIC_DETAIL.search(s):
            return s
        if general is None and _CONCRETE_ERROR.search(s):
            general = s
        elif fallback is None and len(s) >= 4:
            fallback = s
    return general or fallback


def _with_details_hint(lines):
    """Append DETAILS_HINT only when no earlier line already directs the user to Show technical details."""
    if any("Show technical details" in ln for ln in lines):
        return list(lines)
    return list(lines) + [DETAILS_HINT]


def _support_report_line(clean_text):
    m = _REPORT_ZIP.search(clean_text or "")
    if m:
        return f"Saved {m.group(1)} in the reports folder."
    return "The support report zip was saved in the reports folder."


def _cause_line(reason, clean_text, problems, msg=None):
    """Plain-English cause of a blocked, incomplete or failed run."""
    if reason == "run_lock" or _LOCK_REFUSAL.search(clean_text):
        return "Another Conflict Tools run is already working on this game."
    if reason == "interrupted_recovery" or _INTERRUPTED_RECOVERY.search(clean_text):
        return "An earlier Vortex tidy was interrupted, and this run only recovered from it."
    if reason == "game_running" or _GAME_RUNNING.search(clean_text):
        return "Morrowind is running, and the tools do not change files while it is open."
    if _is_missing_exe(clean_text, msg):
        return "Morrowind.exe was not found in this Morrowind folder."
    if _NO_PLUGINS.search(clean_text):
        return "No plugins were found in this Morrowind folder."
    if reason in ("missing_game_dir", "invalid_game_dir", "no_game_dir") or _MISSING_GAME.search(clean_text):
        return "The Morrowind folder could not be found."
    if reason == "user_cancelled":
        return "The run was stopped before it finished."
    if reason == "apply_error" or _APPLY_ERROR.search(clean_text):
        return "An error happened while changes were being applied."
    if problems:
        return "The tool reported a problem: " + problems[0]
    concrete = _first_concrete_error(clean_text)
    if concrete:
        return "The tool reported a problem: " + concrete
    return "The tool stopped with an error."


def _next_line(reason, clean_text, msg=None):
    if reason == "run_lock" or _LOCK_REFUSAL.search(clean_text):
        return "Next: wait for the other run to finish, then try again."
    if reason == "interrupted_recovery" or _INTERRUPTED_RECOVERY.search(clean_text):
        return "Next: press Preview Vortex changes to build a fresh plan, review it, then Apply Vortex changes."
    if reason == "game_running" or _GAME_RUNNING.search(clean_text):
        return "Next: close Morrowind, then try again."
    if _is_missing_exe(clean_text, msg):
        return ("Next: launch Morrowind from your usual launcher or shortcut, or click Change folder to pick the "
                "folder with Morrowind.exe.")
    if _NO_PLUGINS.search(clean_text):
        return ("Next: check that Data Files contains Morrowind.esm and your mods, or click Change folder to pick "
                "the right Morrowind folder.")
    if reason in ("missing_game_dir", "invalid_game_dir", "no_game_dir") or _MISSING_GAME.search(clean_text):
        return "Next: use Find Morrowind to choose your Morrowind folder, then try again."
    return NEXT_DETAILS


def explain_stop(kind, preview, reason, clean_text, problems, changes_applied, msg=None):
    """[lines] for a blocked, cancelled, incomplete or failed run: what stopped, whether anything changed, and
    what to do next (USE-05)."""
    reason = reason or ""
    if kind == "cancelled":
        lines = ["You stopped this run before it finished."]
        lines.append(NOTHING_CHANGED if preview else
                     "Some changes may be incomplete - review Show technical details or use Undo.")
        lines.append("Next: start the action again when you are ready.")
        return lines
    lines = [_cause_line(reason, clean_text, problems, msg=msg)]
    if msg and msg not in lines and not any(msg.rstrip(".") in ln for ln in lines):
        lines.append(msg)
    lines += [p for p in problems if not any(p in ln for ln in lines)]
    if reason == "interrupted_recovery" or _INTERRUPTED_RECOVERY.search(clean_text):
        lines.append("Nothing else was changed.")
    elif kind == "blocked":
        lines.append(NOTHING_CHANGED if (preview or changes_applied is not True) else MAYBE_CHANGED)
    else:
        lines.append(_changed_line(preview, changes_applied))
    lines.append(_next_line(reason, clean_text, msg=msg))
    return lines


_TIDY_UNDONE = re.compile(r"(?i)\b(?:restored|undone|reverted|put back)\b")

_CHECK_UNDO_FLAGS = frozenset({
    "--restore",
    "--restore-all",
    "--redundant-undo",
    "--scriptfix-undo",
    "--clean-up-undo",
    "--longpaths-undo",
    "--restore-unused",
    "--restore-textures",
    "--remove-generated",
    "--restore-dates",
    "--unmerge",
    "--update-saves-undo",
    "--reenable",
})


def find_progress(text):
    """(done, total) from the last "N of M" / "N/M" in the end of text, else None. A tool redraws its counter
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


def parse_gui_result_line(line):
    """Parse one [[GUI_RESULT]] {...} line into a validated dict, or None if not a valid record."""
    s = line.strip()
    if not s.startswith(RESULT_MARKER):
        return None
    m = _RESULT_LINE.match(s)
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    status = data.get("status")
    if not isinstance(status, str) or status not in VALID_STATUSES:
        return None
    return data


def parse_gui_result(text):
    """Return the last valid [[GUI_RESULT]] {...} dict found in text, or None."""
    if not text or RESULT_MARKER not in text:
        return None
    last = None
    for line in text.replace("\r\n", "\n").splitlines():
        rec = parse_gui_result_line(line)
        if rec is not None:
            last = rec
    return last


def strip_gui_result_lines(text):
    """Remove all [[GUI_RESULT]] lines from text so structured protocol records never clutter visible logs."""
    if not text or RESULT_MARKER not in text:
        return text
    out = []
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(RESULT_MARKER):
            continue
        out.append(line)
    return "".join(out)


def infer_action(tool, args=None, preview=True):
    """Identify the requested action from tool + args so summaries never give mismatched next steps."""
    flags = {a.split("=", 1)[0] for a in (args or ()) if isinstance(a, str) and a.startswith("-")}
    if tool == "vortex_tidy":
        if "--pack-report" in flags:
            return "pack_report"
        if "--undo" in flags:
            return "undo"
        if "--apply" in flags:
            return "apply"
        if "--after-mwse-update" in flags:
            return "after_mwse_update"
        return "plan"
    if tool == "mwdialog_check":
        if "--play" in flags:
            return "play"
        if "--undo-all" in flags:
            return "undo_all"
        if flags & _CHECK_UNDO_FLAGS:
            return "undo"
        if "--full" in flags:
            return "full_preview" if preview else "full"
        if flags & {"--fix", "--all", "--clean", "--multipatch", "--sort", "--auto-merge"}:
            return "fix_preview" if preview else "fix"
        return "check" if preview else "fix"
    if tool == "mwdialog_luafix":
        if "--undo" in flags:
            return "undo"
        if "--apply" in flags:
            return "apply"
        if "--core-only" in flags:
            return "core_check" if preview else "core_apply"
        return "plan"
    return "unknown"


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


def _extract_findings(rec, clean_text):
    """Return (counts_dict, has_confirmed_counts) merging optional structured findings with text counts."""
    counts = counts_found(clean_text)
    if isinstance(rec, dict) and isinstance(rec.get("findings"), dict):
        f = rec["findings"]
        parsed = {}
        for src, dst in (("errors", "ERROR"), ("warnings", "WARN"), ("info", "INFO")):
            val = f.get(src)
            if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
                parsed[dst] = val
        if parsed:
            return parsed, True
    return counts, bool(counts)


def _append_findings_and_rows(lines, rows, counts, clean_text):
    for label, n in rows:
        lines.append(f"{label}: {n:,}")
    if counts:
        errors = counts.get("ERROR", 0)
        lines.append(_plural(errors, "error") + ", " + _plural(counts.get("WARN", 0), "warning") + " found.")
        worst = plugin_errors(clean_text)
        for name, n in worst[:5]:
            lines.append(f"  {name}: {_plural(n, 'error')}")
        if len(worst) > 5:
            lines.append(f"  ...and {len(worst) - 5} more plugin(s) with errors.")


def _next_step_for_completion(tool, preview, action, rows, counts, has_counts, clean_text,
                              deployment_required=None, changes_applied=None, structured=False):
    """Return a single plain next-step line (or None) for a completed run."""
    errors = counts.get("ERROR", 0)
    needs_work = bool(rows) or errors > 0

    if action == "pack_report":
        return "Next: click Open reports folder and attach the new zip to an issue on the GitHub page."

    if action == "play":
        return None

    if action in ("undo", "undo_all"):
        if tool == "vortex_tidy":
            if deployment_required is True or (deployment_required is None and (rows or _TIDY_UNDONE.search(clean_text))):
                return "Next: Deploy in Vortex so the game sees the restored files."
            if deployment_required is False:
                return "No Vortex deployment is needed."
            return None
        return "Check Show technical details for what was put back."

    if deployment_required is True:
        return "Next: Deploy in Vortex so the game sees the changes."

    if preview:
        if tool == "mwdialog_check":
            if errors > 0:
                return "Next: press Apply recommended repairs... to repair them (Preview repairs shows what it would do)."
            if has_counts or structured:
                return "Nothing needs fixing."
            return None
        if tool == "vortex_tidy":
            if needs_work:
                return "Next: read the plan, then press Apply Vortex changes."
            if structured or _TIDY_PLAN_SUMMARY.search(clean_text) or _TIDY_NOTHING_TO_FIX.search(clean_text):
                return "Nothing to tidy."
            return None
        return "Next: if the plan looks right, tick --apply and run again."

    # Live / mutating completion
    if tool == "vortex_tidy":
        if deployment_required is False or changes_applied is False:
            return None
        if rows or _TIDY_DONE_SUMMARY.search(clean_text) or _TIDY_APPLIED.search(clean_text):
            return "Next: Deploy in Vortex so the game sees the changes."
        return None
    if tool == "mwdialog_check":
        return "Next: press Play Morrowind to try it. The Undo buttons put things back."
    return None


def summarize(tool, preview, rc, text, *, action=None, args=None, cancelled=False, gui_result=None):
    """(headline, [lines], level) for a finished run.

    preview is True when nothing was meant to change; rc is the tool's exit code (None if unseen);
    action identifies the requested operation (inferred from tool/args/preview if omitted);
    cancelled is True when the user stopped the job; gui_result is an optional parsed [[GUI_RESULT]] dict.
    Returns (headline, lines, level) where level is "ok", "attention", or "problem".
    """
    raw_text = text or ""
    rec = gui_result if (isinstance(gui_result, dict) and gui_result.get("status") in VALID_STATUSES) \
        else parse_gui_result(raw_text)
    clean_text = strip_gui_result_lines(raw_text)

    act = action or (rec.get("operation") if isinstance(rec, dict) and isinstance(rec.get("operation"), str) else None) \
        or infer_action(tool, args, preview)

    rows = summary_rows(clean_text)
    problems = problem_lines(clean_text)
    counts, has_counts = _extract_findings(rec, clean_text)
    errors = counts.get("ERROR", 0)

    msg = None
    if isinstance(rec, dict) and isinstance(rec.get("message"), str) and is_plain(rec["message"]):
        msg = rec["message"].strip()

    # 1. Explicit user cancellation always wins (never report normal completion)
    if cancelled or (rec is not None and rec["status"] == "cancelled"):
        head = "Stopped before finishing."
        lines = explain_stop("cancelled", preview, "user_cancelled", clean_text, [], None)
        if msg:
            lines.insert(1, msg)
        level = "attention" if preview else "problem"
        return head, _with_details_hint(lines), level

    # 2. Structured [[GUI_RESULT]] record
    if rec is not None:
        status = rec["status"]
        reason = rec.get("reason") or ""
        deployment_required = rec.get("deployment_required")
        changes_applied = rec.get("changes_applied")
        lines = []

        if status == "blocked":
            head = "Another Conflict Tools run is already in progress." if reason == "run_lock" \
                else "Could not run right now."
            lines += explain_stop("blocked", preview, reason, clean_text, problems, changes_applied, msg)
            return head, _with_details_hint(lines), "problem"

        if status == "incomplete":
            head = "This did not finish completely."
            lines += explain_stop("incomplete", preview, reason, clean_text, problems, changes_applied, msg)
            if deployment_required is True and reason != "interrupted_recovery":
                lines.append("Deploy in Vortex so the game sees the changes that were made.")
            return head, _with_details_hint(lines), "problem"

        if status == "failed":
            head = "This stopped before it finished."
            lines += explain_stop("failed", preview, reason, clean_text, problems, changes_applied, msg)
            return head, _with_details_hint(lines), "problem"

        if status == "completed_with_findings":
            _append_findings_and_rows(lines, rows, counts, clean_text)
            if msg and msg not in lines:
                lines.append(msg)
            lines += [p for p in problems if not any(p in ln for ln in lines)]
            head = "Preview finished. Nothing was changed." if preview \
                else "Finished, but some things need your attention."
            nxt = _next_step_for_completion(
                tool, preview, act, rows, counts, has_counts, clean_text,
                deployment_required=deployment_required, changes_applied=changes_applied, structured=True,
            )
            if nxt:
                lines.append(nxt)
            return head, _with_details_hint(lines), "attention"

        # status == "completed_ok"
        _append_findings_and_rows(lines, rows, counts, clean_text)
        if act == "pack_report":
            lines.append(_support_report_line(clean_text))
        if msg and msg not in lines:
            lines.append(msg)
        if act == "pack_report":
            head = "Support report ready."
        elif preview:
            head = "Preview finished. Nothing was changed."
        else:
            head = "Morrowind started." if act == "play" else "Finished."
        nxt = _next_step_for_completion(
            tool, preview, act, rows, counts, has_counts, clean_text,
            deployment_required=deployment_required, changes_applied=changes_applied, structured=True,
        )
        if nxt:
            lines.append(nxt)
        return head, _with_details_hint(lines), "ok"

    # 3. Fallback when [[GUI_RESULT]] is missing or malformed
    lines = []

    if _LOCK_REFUSAL.search(clean_text):
        return (
            "Another Conflict Tools run is already in progress.",
            _with_details_hint(explain_stop("blocked", preview, "run_lock", clean_text, [], False)),
            "problem",
        )

    if _INTERRUPTED_RECOVERY.search(clean_text):
        return (
            "This did not finish completely.",
            _with_details_hint(explain_stop("incomplete", preview, "interrupted_recovery", clean_text, [], False)),
            "problem",
        )

    if rc is not None and rc >= 2:
        head = "This stopped before it finished."
        lines += explain_stop("failed", preview, "", clean_text, problems, None)
        return head, _with_details_hint(lines), "problem"

    # rc == 1: mwdialog_check exits 1 on a completed scan with errors; otherwise rc == 1 without
    # a confirmed scan/summary is treated conservatively as failed/uncertain.
    if rc == 1 and not (tool == "mwdialog_check" and has_counts):
        head = "This stopped before it finished."
        _append_findings_and_rows(lines, rows, counts, clean_text)
        lines += explain_stop("failed", preview, "", clean_text, problems, None)
        return head, _with_details_hint(lines), "problem"

    _append_findings_and_rows(lines, rows, counts, clean_text)
    lines += [p for p in problems if not any(p in ln for ln in lines)]

    if act == "pack_report" and rc in (0, None):
        lines.append(_support_report_line(clean_text))
        head = "Support report ready."
    elif preview:
        head = "Preview finished. Nothing was changed." if (rc in (0, None) or has_counts) else \
            "Preview finished with things that need attention. Nothing was changed."
    else:
        if act == "play" and rc in (0, None):
            head = "Morrowind started."
        else:
            head = "Finished." if rc in (0, None) else "Finished, but some things need your attention."

    nxt = _next_step_for_completion(
        tool, preview, act, rows, counts, has_counts, clean_text,
        deployment_required=None, changes_applied=None, structured=False,
    )
    if nxt:
        lines.append(nxt)

    level = "attention" if (rc == 1 or errors) else "ok"
    return head, _with_details_hint(lines), level
