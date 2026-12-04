"""release.py - build the beta zip players download: dist\\conflict-tools-<version>.zip, holding a conflict-tools\\
folder with what deploy.py ships, taken from the last commit (HEAD), except files in RELEASE_EXCLUDE. Unzip it into
the Morrowind folder.

Usage: python release.py [VERSION]      VERSION defaults to `git describe --tags --always` (e.g. v0.9-beta or a1b2c3d)
       python release.py --check ZIP    check a zip (one repackaged by hand too) holds one conflict-tools\\ folder only
Python 3.9+, standard library only. Credit: dej (dejunai).
"""
import os
import subprocess
import sys
import zipfile

import mwdialog_version

import deploy

HERE = os.path.dirname(os.path.abspath(__file__))

# Paths deploy.py may ship that stay out of the release zip until tested.
RELEASE_EXCLUDE = ("gui/**",)


def git(*args):
    return subprocess.run(["git", "-C", HERE, *args], capture_output=True, text=True, check=True).stdout.strip()


def release_files(ship):
    """Source paths from deploy.ship_list(...) that go in the zip; RELEASE_EXCLUDE wins."""
    return [src for src, _dst in ship if not any(deploy.matches(p, src) for p in RELEASE_EXCLUDE)]


def zip_problems(path):
    """Why a zip isn't one conflict-tools/ tree (a second copy, or files outside it); [] when it is."""
    names = zipfile.ZipFile(path).namelist()
    out = [f"outside conflict-tools/: {n}" for n in names if not n.startswith("conflict-tools/")][:5]
    checkers = [n for n in names if n.rsplit("/", 1)[-1] == "mwdialog_check.py"]
    if checkers != ["conflict-tools/mwdialog_check.py"]:
        out.append(f"mwdialog_check.py should be once, at conflict-tools/: {checkers}")
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--check"] and len(argv) == 2:
        bad = zip_problems(argv[1])
        print("\n".join(bad) or f"{argv[1]}: one conflict-tools/ tree")
        return 1 if bad else 0
    version = argv[0] if argv else git("describe", "--tags", "--always")
    want = mwdialog_version.__version__
    got = version[1:] if version[:1] in "vV" and len(version) > 1 and version[1:2].isdigit() else version
    exp = want[1:] if want[:1] in "vV" and len(want) > 1 and want[1:2].isdigit() else want
    if got != exp:
        sys.exit(f"release.py: VERSION {version} does not match __version__ ({want})")
    ship = deploy.ship_list(deploy.tracked_files(HERE), deploy.read_manifest())
    files = release_files(ship)
    renamed = [f"{src} => {dst}" for src, dst in ship if src != dst and src in files]
    if renamed:                                   # git archive keeps paths, so a manifest rename can't be honoured
        sys.exit("release.py can't ship renamed files yet:\n  " + "\n  ".join(renamed))
    dirty = git("status", "--porcelain", "--", *files)
    if dirty:
        print("These shipped files have uncommitted changes; the zip holds the committed versions:\n" + dirty)
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    out = os.path.join(HERE, "dist", f"conflict-tools-{version}.zip")
    # git archive writes each file as a checkout would (.gitattributes: LF, .bat files CRLF)
    subprocess.run(["git", "-C", HERE, "archive", "--format=zip", "--prefix=conflict-tools/", "-o", out, "HEAD",
                    "--", *files], check=True)
    bad = zip_problems(out)
    if bad:
        sys.exit(f"{out}:\n  " + "\n  ".join(bad))
    print(f"{out}: {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
