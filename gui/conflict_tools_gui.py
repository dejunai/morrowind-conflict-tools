r"""conflict_tools_gui.py - a window of checkboxes for mwdialog_check, vortex_tidy and mwdialog_luafix.

It builds the command line and runs it in a console window, where the tools' questions work as usual. The
switches are read from each tool's own parser, so a new switch shows up here by itself. A layered switch
(--all, --full) shows what it runs as ticked and locked, and only the layered switch is passed.

  gui\Conflict Tools GUI.bat     (or: py -3 gui\conflict_tools_gui.py)
Everything for the GUI lives in this gui\ folder (its test in gui\tests\); the tools are one folder up.

Credit: dej (dejunai)."""
import argparse
import os
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)                              # this folder sits in the tools' folder
sys.path.insert(0, TOOLS)


def game_dir():
    """The folder the tools run in, as their launchers decide: the Morrowind folder when the tools' folder is a
    subfolder of it, else the tools' folder."""
    up = os.path.dirname(TOOLS)
    if any(os.path.exists(os.path.join(up, n)) for n in ("Morrowind.exe", "Morrowind.ini")):
        return up
    return TOOLS


def tools():
    """[(tab name, script, parser, {layered switch: switches it runs}, switches ticked at start)]"""
    import mwdialog_check
    import mwdialog_luafix
    import vortex_tidy
    return [("vortex_tidy", "vortex_tidy.py", vortex_tidy.tidy_parser(), {}, set()),      # a Vortex user runs it first
            ("mwdialog_check", "mwdialog_check.py", mwdialog_check.check_parser(), mwdialog_check.INCLUDES,
             {"--dry-run"}),
            ("mwdialog_luafix", "mwdialog_luafix.py", mwdialog_luafix.luafix_parser(), {}, set())]


# The switches shown up front; every other one (and any a tool adds later) is under Advanced.
BASIC = {
    "vortex_tidy": {"--only", "--skip", "--apply", "--yes", "--undo", "--no-assets", "--no-lua", "--lua-only",
                    "--pack-report"},
    "mwdialog_check": {"data_dir", "--only", "--min-severity", "--fix", "--dry-run", "--yes", "--all", "--full",
                       "--clean", "--multipatch", "--asset-check", "--cell-conflicts", "--redundant", "--auto-merge",
                       "--unmerge", "--sort", "--restore-dates", "--undo-all", "--scriptfix", "--play"},
    "mwdialog_luafix": {"paths", "--apply", "--yes", "--undo", "--diff", "--all"},
}

# The Common menu: (label, launcher beside the tools, its switches). The launchers run as a double-click does.
COMMON = [
    ("Build Report", "mwdialog_check.bat", []),
    ("Build Tidy Plan", "vortex_tidy.bat", []),
    ("Apply Tidy Plan", "vortex_tidy.bat", ["--apply"]),
    ("Preview Fixes and Patches", "mwdialog_check.bat", ["--all", "--dry-run"]),
    ("Fix and Patch", "mwdialog_check.bat", ["--all"]),
]


def is_basic(tool, f):
    return (f["flag"] or f["dest"]) in BASIC.get(tool, ())


HIDDEN = {"--convert-omwscripts", "--no-convert-omwscripts", "--openmw-cfg", "--patch-esm"}        # not offered in the GUI


def plan_files():
    """{plan file: mtime} for the plans the tools write (tidy's and luafix's, mwdialog_check's merge plan)."""
    import glob
    import mwdialog_paths as MP
    out = {}
    for d in {MP.PLANS_DIR, MP.GENERATED_DIR, game_dir()}:
        for p in glob.glob(os.path.join(d, "*_plan.txt")):
            try:
                out[p] = os.path.getmtime(p)
            except OSError:
                pass
    return out


def new_plans(before, now):
    """The plans written or rewritten since `before`, both {path: mtime}."""
    return sorted(p for p, t in now.items() if before.get(p) != t)



def _field_flag(option_strings):
    """The switch the GUI shows. Prefer the current --scriptfix names when an older --soundfix alias is also listed."""
    if not option_strings:
        return ""
    for s in option_strings:
        if s.startswith("--scriptfix") or s == "--no-scriptfix":
            return s
    return option_strings[-1]


def fields(parser):
    """[(group title, [field])] in the parser's order. A field is a dict: flag ('' for a positional), dest,
    kind ('check', 'choice' or 'text'), help, choices, default, many (several values), group (mutually
    exclusive group index or None)."""
    exclusive = {}
    for i, g in enumerate(parser._mutually_exclusive_groups):
        for a in g._group_actions:
            exclusive[a] = i
    out = []
    for group in parser._action_groups:
        rows = []
        for a in group._group_actions:
            if isinstance(a, (argparse._HelpAction, argparse._VersionAction)) or a.help == argparse.SUPPRESS \
                    or (a.option_strings and _field_flag(a.option_strings) in HIDDEN):
                continue
            if a.nargs == 0:
                kind = "check"
            elif a.choices:
                kind = "choice"
            else:
                kind = "text"
            # only a plain value is a default to show; a sentinel such as object() means "not given"
            plain = isinstance(a.default, (str, int, float)) and not isinstance(a.default, bool)
            default = a.default if plain and a.default != argparse.SUPPRESS else ""
            rows.append({"flag": _field_flag(a.option_strings), "dest": a.dest, "kind": kind,
                         "help": a.help or "",
                         # a blank first choice when there is no default: leaves the switch out
                         "choices": ([""] if default == "" else []) + [str(c) for c in a.choices or ()],
                         "default": str(default),
                         "many": a.nargs in ("+", "*") or isinstance(a, argparse._AppendAction),
                         "append": isinstance(a, argparse._AppendAction), "group": exclusive.get(a)})
        if rows:
            out.append((group.title, rows))
    return out


def locked(values, includes):
    """The switches a ticked layered switch already runs."""
    return {c for parent, kids in includes.items() if values.get(parent) is True for c in kids}


def argv_for(groups, values, includes):
    """The arguments for these values (flag or dest -> True/False/text); locked switches are left out."""
    lock = locked(values, includes)
    pos, opt = [], []
    for _title, rows in groups:
        for f in rows:
            key = f["flag"] or f["dest"]
            v = values.get(key)
            if f["kind"] == "check":
                if v is True and key not in lock:
                    opt.append(key)
                continue
            v = (v or "").strip()
            if not v or (f["kind"] == "choice" and v == f["default"]):
                continue
            parts = shlex.split(v, posix=False) if f["many"] else [v]
            parts = [p[1:-1] if len(p) > 1 and p[0] == p[-1] == '"' else p for p in parts]
            if not f["flag"]:
                pos += parts
            elif f["append"]:
                for p in parts:
                    opt += [key, p]
            else:
                opt += [key] + parts
    return pos + opt


def run_in_console(script, args):
    """Start `python script args` in its own console window, which stays open at the end."""
    exe = sys.executable
    console = os.path.join(os.path.dirname(exe), "python.exe")   # under pythonw.exe a child would get no console
    if os.path.basename(exe).lower() == "pythonw.exe" and os.path.exists(console):
        exe = console
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    return subprocess.Popen([exe, os.path.abspath(__file__), "--run", os.path.join(TOOLS, script)] + args,
                     cwd=game_dir(), creationflags=flags)


def run_launcher(bat, args):
    """Start one of the tools' .bat launchers in its own console, as a double-click (with these switches) does."""
    line = subprocess.list2cmdline([os.path.join(TOOLS, bat)] + args)
    # cmd /c "<line>": the outer quotes keep a quoted launcher path (Program Files) intact
    return subprocess.Popen(f'cmd /c "{line}"', cwd=TOOLS, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def run_and_pause(argv):
    """--run SCRIPT ARGS: the console side of Run - run the tool, then wait for Enter."""
    script, args = argv[0], argv[1:]
    print(subprocess.list2cmdline([os.path.basename(script)] + args) + "\n")
    rc = subprocess.call([sys.executable, script] + args, cwd=game_dir())
    print(f"\nFinished (exit code {rc}).")
    try:
        input("Press Enter to close this window.")
    except EOFError:
        pass
    return rc


def gui():
    import tkinter as tk
    from tkinter import filedialog, ttk

    from mwmanager_theme import COLORS, apply_theme    # a copy of MWManager's, kept unchanged
    from plain_help import NO_DETAILS, PLAIN

    root = tk.Tk()
    root.title("Morrowind Conflict Tools")
    root.geometry("980x760")
    style = apply_theme(root)
    style.map("TEntry", fieldbackground=[("readonly", COLORS["surface"])])    # clam's readonly default is light
    # own tab bar, so the advanced luafix tab can sit apart on the right; the notebook's tabs are hidden
    style.layout("Bare.TNotebook.Tab", [])
    style.configure("Tab.Toolbutton", background=COLORS["surface"], foreground=COLORS["muted"], padding=(14, 6))
    style.map("Tab.Toolbutton", background=[("selected", COLORS["surface_alt"]), ("active", COLORS["raised"])],
              foreground=[("selected", COLORS["gold"]), ("active", COLORS["text_strong"])])
    # a themed menu button, not root's menu bar: Windows draws that bar light whatever the theme says
    style.configure("TMenubutton", background=COLORS["surface_alt"], foreground=COLORS["text"],
                    arrowcolor=COLORS["gold"], padding=(12, 5))
    style.map("TMenubutton", background=[("active", COLORS["raised"])], foreground=[("active", COLORS["text_strong"])])
    menus = ttk.Frame(root)
    menus.pack(fill="x", padx=6, pady=(6, 0))
    common = ttk.Menubutton(menus, text="Common")
    common.pack(side="left")
    drop = tk.Menu(common, tearoff=False)
    for label, bat, switches in COMMON:
        drop.add_command(label=label, command=lambda b=bat, s=switches: watch(run_launcher(b, s), plan_files(), {}))
    common["menu"] = drop
    tabbar = ttk.Frame(root)
    tabbar.pack(fill="x", padx=6, pady=(6, 0))
    tab = tk.IntVar(value=0)
    book = ttk.Notebook(root, style="Bare.TNotebook")
    book.pack(fill="both", expand=True, padx=6, pady=(0, 6))
    pages = []

    def page(name, script, parser, includes, start):
        frame = ttk.Frame(book)
        book.add(frame, text=name)
        ttk.Radiobutton(tabbar, text=name, variable=tab, value=len(pages), style="Tab.Toolbutton",
                        command=lambda: book.select(tab.get())).pack(
            side="right" if name == "mwdialog_luafix" else "left", padx=(0, 2))
        groups = fields(parser)
        top = ttk.Frame(frame)
        top.pack(fill="x", padx=4, pady=4)
        ttk.Label(top, text="Find a switch:").pack(side="left")
        find = tk.StringVar()
        ttk.Entry(top, textvariable=find, width=40).pack(side="left", padx=4)
        canvas = tk.Canvas(frame, highlightthickness=0)
        bar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.bind("<Enter>", lambda e: canvas.bind_all(
            "<MouseWheel>", lambda ev: canvas.yview_scroll(int(-ev.delta / 120), "units")))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        vars_, widgets, rows_of, own = {}, {}, [], {}
        exclusive = {}
        basic = ttk.Frame(inner)
        basic.pack(fill="x")
        n_adv = sum(1 for _t, rows in groups for f in rows if not is_basic(name, f))
        open_adv = tk.BooleanVar(value=False)
        toggle = ttk.Button(inner, text=f"▶ Advanced ({n_adv} switches)", style="Toolbar.TButton",
                            command=lambda: (open_adv.set(not open_adv.get()), filt()))
        if n_adv:
            toggle.pack(anchor="w", padx=4, pady=(8, 4))
        adv = ttk.Frame(inner)
        boxes = {}

        def box_for(area, title):
            if (area, title) not in boxes:
                boxes[area, title] = ttk.LabelFrame(area, text=title)
                boxes[area, title].pack(fill="x", padx=4, pady=4, anchor="w")
            return boxes[area, title]

        for title, rows in groups:
            for f in rows:
                box = box_for(basic if is_basic(name, f) else adv, title)
                key = f["flag"] or f["dest"]
                row = ttk.Frame(box)
                row.pack(fill="x", padx=4, pady=1, anchor="w")
                label = key if f["flag"] else f"{f['dest']} (folder or file)"
                if f["kind"] == "check":
                    v = tk.BooleanVar(value=key in start)
                    w = ttk.Checkbutton(row, text=label, variable=v, command=lambda k=key: changed(k))
                    w.pack(side="left")
                else:
                    ttk.Label(row, text=label, width=24).pack(side="left")
                    v = tk.StringVar(value=f["default"] if f["kind"] == "choice" else "")
                    if f["kind"] == "choice":
                        w = ttk.Combobox(row, textvariable=v, values=f["choices"], state="readonly", width=20)
                    else:
                        w = ttk.Entry(row, textvariable=v, width=50)
                    w.pack(side="left")
                    if not f["flag"]:
                        ttk.Button(row, text="Browse...", command=lambda var=v: var.set(
                            filedialog.askdirectory() or var.get())).pack(side="left", padx=4)
                    v.trace_add("write", lambda *_: preview())
                if key in NO_DETAILS.get(name, ()):
                    f = dict(f, help=PLAIN[name][key])  # neither shown nor searched
                plain = PLAIN.get(name, {}).get(key, f["help"])
                short = plain + ("   ▸ details" if plain != f["help"] else "")
                help_ = ttk.Label(box, text=short, style="Muted.TLabel", wraplength=880, justify="left")
                help_.pack(fill="x", padx=28, anchor="w")
                if plain != f["help"]:                # a click swaps in the tool's own full text, and back
                    help_.configure(cursor="hand2")
                    help_.bind("<Button-1>", lambda e, w=help_, a=short, b=f["help"] + "   ▴ less":
                               w.configure(text=b if w.cget("text") == a else a))
                f = dict(f, plain=plain)
                vars_[key], widgets[key] = v, w
                rows_of.append((f, row, help_, box))
                if f["group"] is not None:
                    exclusive.setdefault(f["group"], []).append(key)

        def values():
            return {k: v.get() for k, v in vars_.items()}

        def changed(key):
            for keys in exclusive.values():          # mutually exclusive: ticking one unticks the others
                if key in keys and vars_[key].get():
                    for other in keys:
                        if other != key and isinstance(vars_[other], tk.BooleanVar):
                            vars_[other].set(False)
            lock = locked(values(), includes)
            for kids in includes.values():
                for k in kids:
                    if k not in vars_:
                        continue
                    if k in lock:
                        if str(widgets[k].cget("state")) != "disabled":
                            own[k] = vars_[k].get()
                        vars_[k].set(True)
                        widgets[k].configure(state="disabled")
                    elif str(widgets[k].cget("state")) == "disabled":
                        widgets[k].configure(state="normal")
                        vars_[k].set(own.pop(k, False))
            preview()

        def filt(*_):
            text = find.get().strip().lower()
            for box in boxes.values():
                box.pack_forget()
            shown = set()
            for f, row, help_, box in rows_of:
                row.pack_forget()
                help_.pack_forget()
            hits = 0
            for f, row, help_, box in rows_of:
                if not text or text in " ".join((f["flag"], f["dest"], f["plain"], f["help"])).lower():
                    if box.master is adv:
                        if not (open_adv.get() or text):  # a search looks under Advanced too
                            continue
                        hits += 1
                    if box not in shown:
                        box.pack(fill="x", padx=4, pady=4, anchor="w")
                        shown.add(box)
                    row.pack(fill="x", padx=4, pady=1, anchor="w")
                    help_.pack(fill="x", padx=28, anchor="w")
            show = open_adv.get() or (text and hits)
            toggle.configure(text=("▼" if show else "▶") + f" Advanced ({n_adv} switches)")
            if show:
                adv.pack(fill="x", after=toggle)
            else:
                adv.pack_forget()
            canvas.yview_moveto(0)

        find.trace_add("write", filt)
        filt()

        def args():
            return argv_for(groups, values(), includes)

        pages.append((script, args, changed))

    cmd = tk.StringVar()

    def current():
        return pages[book.index(book.select())]

    def preview(*_):
        if pages:
            script, args, _c = current()
            cmd.set(subprocess.list2cmdline(["py", "-3", script] + args()))

    for t in tools():
        page(*t)
    for _s, _a, changed in pages:
        changed("")                                  # lock what the ticked-at-start switches include
    book.bind("<<NotebookTabChanged>>", preview)

    bottom = ttk.Frame(root)
    bottom.pack(fill="x", padx=6, pady=6)
    ttk.Label(bottom, text="Command:").pack(side="left")
    ttk.Entry(bottom, textvariable=cmd, state="readonly").pack(side="left", fill="x", expand=True, padx=4)

    def copy():
        root.clipboard_clear()
        root.clipboard_append(cmd.get())

    def show_plan(path):
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            return
        if all(not ln.strip() or ln.lstrip().startswith("#") for ln in text.splitlines()):
            return                               # blank, or only the "# applied" note an --apply leaves
        win = tk.Toplevel(root)
        win.title(os.path.basename(path))
        win.geometry("900x640")
        bar = ttk.Scrollbar(win, orient="vertical")
        box = tk.Text(win, wrap="none", font="TkFixedFont", yscrollcommand=bar.set)
        bar.configure(command=box.yview)
        bar.pack(side="right", fill="y")
        box.pack(fill="both", expand=True)
        box.insert("1.0", text)
        box.configure(state="disabled")

    def watch(proc, before, last):
        """Every 2 s while the console is open: open each plan written since Run, once its file stops changing."""
        now = plan_files()
        for p in new_plans(before, now):
            if last.get(p) == now[p]:            # unchanged since the last look: finished writing
                before[p] = now[p]
                show_plan(p)
        if proc.poll() is None or new_plans(before, now):
            root.after(2000, watch, proc, before, now)

    def run():
        script, args, _c = current()
        before = plan_files()
        watch(run_in_console(script, args()), before, {})

    ttk.Button(bottom, text="Copy", command=copy).pack(side="left")
    ttk.Button(bottom, text="Run in a console", command=run, style="Primary.TButton").pack(side="left", padx=4)
    preview()
    root.mainloop()
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--run"]:
        sys.exit(run_and_pause(sys.argv[2:]))
    sys.exit(gui())
