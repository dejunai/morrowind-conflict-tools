"""release.py - build the beta zip players download: dist\\conflict-tools-<version>.zip, holding a conflict-tools\\
folder with what deploy.py ships, taken from the last commit (HEAD), except files in RELEASE_EXCLUDE, and
dist\\"Release Notes vX.Y[.Z] Beta.md" at the zip root. Unzip it into the Morrowind folder.

Usage: python release.py [VERSION]      VERSION defaults to `git describe --tags --always` (e.g. v0.9-beta or a1b2c3d)
       python release.py --check ZIP    check a zip (one repackaged by hand too) holds one conflict-tools\\ folder
                                        and one Release Notes v... Beta.md at the root
Python 3.9+, standard library only. Credit: dej (dejunai).
"""
import os
import re
import subprocess
import sys
import zipfile

import mwdialog_version

import deploy

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")

# Paths that stay out of the release zip: the checkbox GUI until tested, and planning docs.
RELEASE_EXCLUDE = ("gui/**", "docs/dev/No-Pack/**")

# "Release Notes v0.97 Beta.md" or "Release Notes v0.97.1 Beta.md" at the zip root only.
NOTES_NAME = re.compile(r"^Release Notes v\d+\.\d+(?:\.\d+)? Beta\.md$")


def git(*args):
    return subprocess.run(["git", "-C", HERE, *args], capture_output=True, text=True, check=True).stdout.strip()


def release_files(ship):
    """Source paths from deploy.ship_list(...) that go in the zip; RELEASE_EXCLUDE wins."""
    return [src for src, _dst in ship if not any(deploy.matches(p, src) for p in RELEASE_EXCLUDE)]


def release_notes_name(version):
    """'Release Notes v0.97.1 Beta.md' from 'v0.97.1-beta' or '0.97.1-beta'."""
    got = version[1:] if version[:1] in "vV" and len(version) > 1 and version[1:2].isdigit() else version
    if got.lower().endswith("-beta"):
        got = got[:-5]
    return f"Release Notes v{got} Beta.md"


def _is_nopack_path(name):
    """True when a zip entry is under docs/dev/No-Pack (any prefix, any slash style)."""
    parts = name.replace("\\", "/").lower().strip("/").split("/")
    return any(parts[i:i + 3] == ["docs", "dev", "no-pack"] for i in range(len(parts) - 2))


def zip_problems(path):
    """Why a zip isn't one conflict-tools/ tree plus one root Release Notes file; [] when it is."""
    names = [n.replace("\\", "/") for n in zipfile.ZipFile(path).namelist()]
    outside = [n for n in names if not n.startswith("conflict-tools/")]
    notes = [n for n in outside if NOTES_NAME.match(n)]
    other = [n for n in outside if n not in notes]
    out = [f"outside conflict-tools/: {n}" for n in other][:5]
    if len(notes) != 1:
        if not notes:
            out.append("missing Release Notes v... Beta.md at the zip root")
        else:
            out.append(f"Release Notes should be once, at the zip root: {notes}")
    checkers = [n for n in names if n.rsplit("/", 1)[-1] == "mwdialog_check.py"]
    if checkers != ["conflict-tools/mwdialog_check.py"]:
        out.append(f"mwdialog_check.py should be once, at conflict-tools/: {checkers}")
    nopack = [n for n in names if _is_nopack_path(n)]
    if nopack:
        out.append("docs/dev/No-Pack should not be in the zip: " + ", ".join(nopack[:5]))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--check"] and len(argv) == 2:
        bad = zip_problems(argv[1])
        print("\n".join(bad) or f"{argv[1]}: one conflict-tools/ tree and release notes")
        return 1 if bad else 0
    version = argv[0] if argv else git("describe", "--tags", "--always")
    want = mwdialog_version.__version__
    got = version[1:] if version[:1] in "vV" and len(version) > 1 and version[1:2].isdigit() else version
    exp = want[1:] if want[:1] in "vV" and len(want) > 1 and want[1:2].isdigit() else want
    if got != exp:
        sys.exit(f"release.py: VERSION {version} does not match __version__ ({want})")
    notes_name = release_notes_name(version)
    notes_src = os.path.join(DIST, notes_name)
    if not os.path.isfile(notes_src):
        sys.exit(f"release.py: missing release notes: {notes_src}")
    ship = deploy.ship_list(deploy.tracked_files(HERE), deploy.read_manifest())
    files = release_files(ship)
    renamed = [f"{src} => {dst}" for src, dst in ship if src != dst and src in files]
    if renamed:                                   # git archive keeps paths, so a manifest rename can't be honoured
        sys.exit("release.py can't ship renamed files yet:\n  " + "\n  ".join(renamed))
    dirty = git("status", "--porcelain", "--", *files)
    if dirty:
        print("These shipped files have uncommitted changes; the zip holds the committed versions:\n" + dirty)
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, f"conflict-tools-{version}.zip")
    # git archive writes each file as a checkout would (.gitattributes: LF, .bat files CRLF)
    subprocess.run(["git", "-C", HERE, "archive", "--format=zip", "--prefix=conflict-tools/", "-o", out, "HEAD",
                    "--", *files], check=True)
    with open(notes_src, "rb") as fh:
        notes = fh.read()
    with zipfile.ZipFile(out, "a") as zf:
        zf.writestr(notes_name, notes, compress_type=zipfile.ZIP_DEFLATED)
    bad = zip_problems(out)
    if bad:
        sys.exit(f"{out}:\n  " + "\n  ".join(bad))
    print(f"{out}: {len(files) + 1} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
