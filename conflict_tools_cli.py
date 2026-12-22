"""conflict_tools_cli.py - unified CLI entrypoint for Morrowind Conflict Tools.

Routes subcommands to the individual tools while keeping bare switches (or no subcommand)
pointed at mwdialog_check:

  conflict-tools.exe [check] [args...]    mwdialog_check (default for bare switches)
  conflict-tools.exe tidy [args...]       vortex_tidy
  conflict-tools.exe luafix [args...]     mwdialog_luafix
  conflict-tools.exe paths [args...]      mwdialog_paths (--deploy-lua, --undo-lua-prune)
  conflict-tools.exe logcapture [args...] mwdialog_logcapture (internal watcher)

Individual .py scripts remain runnable standalone for power users.
Credit: dej (dejunai).
"""
import os
import sys

if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mwdialog_console as MC  # noqa: E402
import mwdialog_version  # noqa: E402

SUBCOMMANDS = ("check", "tidy", "luafix", "paths", "logcapture")


def _print_help():
    prog = "conflict-tools.exe" if getattr(sys, "frozen", False) else "conflict_tools_cli.py"
    print(
        f"{mwdialog_version.version_label()}\n"
        f"\n"
        f"Usage:\n"
        f"  {prog} [check] [mwdialog_check switches...]\n"
        f"  {prog} tidy [vortex_tidy switches...]\n"
        f"  {prog} luafix [mwdialog_luafix switches...]\n"
        f"  {prog} paths [--deploy-lua | --undo-lua-prune] [--data-dir PATH]\n"
        f"\n"
        f"Subcommands:\n"
        f"  check       Scan, clean, fix, sort, merge, patch, and play Morrowind (default)\n"
        f"  tidy        Tidy mods in Vortex's staging folder\n"
        f"  luafix      Inspect and patch known MWSE Lua bugs\n"
        f"  paths       Deploy suite Lua or undo a Lua prune\n"
        f"\n"
        f"Any bare switch (such as --dry-run, --full, --play, --version) runs 'check'.\n"
        f"Run '{prog} <subcommand> --help' for that tool's full switches."
    )


def _run_check(argv):
    import mwdialog_check
    rc = mwdialog_check.main(argv)
    return mwdialog_check.finish_requested_play(rc)


def _run_tidy(argv):
    import vortex_tidy
    try:
        return vortex_tidy.main(argv)
    finally:
        ah = sys.modules.get("mwdialog_assets")
        if ah is not None:
            ah.broken_models_notice()


def _run_luafix(argv):
    import mwdialog_luafix
    return mwdialog_luafix.main(argv)


def _run_paths(argv):
    import mwdialog_paths
    return mwdialog_paths._main(argv)


def _run_logcapture(argv):
    import mwdialog_logcapture
    return mwdialog_logcapture.main(argv)


_DISPATCH = {
    "check": _run_check,
    "tidy": _run_tidy,
    "luafix": _run_luafix,
    "paths": _run_paths,
    "logcapture": _run_logcapture,
}


def dispatch(argv):
    """Return (subcommand_name, remaining_argv) for the given CLI argument list."""
    args = list(argv)
    if args and args[0].lower() in _DISPATCH:
        return args[0].lower(), args[1:]
    return "check", args


def configure_stdin():
    """Read stdin as UTF-8 (answers and paths sent by the GUI's prompt bridge), never the ANSI code page."""
    stream = getattr(sys, "stdin", None)
    if stream is not None and hasattr(stream, "reconfigure"):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError, AttributeError):
            pass


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    configure_stdin()
    MC.install_input_hook()
    if args in (["-h"], ["--help"], ["help"]):
        _print_help()
        return 0
    sub, rest = dispatch(args)
    rc = _DISPATCH[sub](rest)
    return 0 if rc is None else int(rc)


def run(argv=None):
    """main(), with a file-system error reported as one clean line instead of a traceback. In GUI mode a
    failed [[GUI_RESULT]] (changes_applied false) is emitted, unless the tool already emitted its own."""
    try:
        return main(argv)
    except OSError as e:
        print(f"conflict-tools: {e.strerror or e}" + (f" ({e.filename})" if getattr(e, "filename", None) else ""),
              file=sys.stderr)
        if MC.is_gui_mode():
            MC.emit_gui_result("conflict_tools_cli", "run", "failed", reason="os_error", changes_applied=False,
                               message=str(e.strerror or e))
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
