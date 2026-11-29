"""The shipped mwcriminal knock wav (Sound/mwcriminal/knock.wav) is the pinned
Pixabay clip, and the source/licence note travels with the mod."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAV = ROOT / "lua tools" / "Sound" / "mwcriminal" / "knock.wav"
NOTICE = ROOT / "lua tools" / "MWSE" / "mods" / "mwsuite" / "mwcriminal" / "NOTICE.md"
MCM = ROOT / "lua tools" / "MWSE" / "mods" / "mwsuite" / "mwcriminal" / "mcm.lua"
# written out here on purpose: changing the wav means changing this pin, NOTICE.md and the MCM credit together
PIN = "8e2ec6fc13e0ccb54ebd1f883c58f560f91c822bb5f194901e82e25564c70fd2"
SOURCE = "https://pixabay.com/sound-effects/film-special-effects-door-knock-291150/"
LICENSE = "https://pixabay.com/service/license-summary/"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_the_shipped_knock_wav_is_the_pinned_pixabay_clip():
    assert WAV.is_file(), "lua tools/Sound/mwcriminal/knock.wav is missing"
    assert sha256(WAV) == PIN


def test_the_pin_agrees_with_the_notice_and_the_mcm_credit():
    notice = NOTICE.read_text(encoding="utf-8")
    mcm = MCM.read_text(encoding="utf-8")
    assert PIN in notice
    assert SOURCE in notice
    assert "Pixabay Content License" in notice
    assert LICENSE in notice
    assert SOURCE in mcm
    assert "Pixabay Content License" in mcm
    # no apology for borrowing abot's knock file: that wav is not shipped
    assert "apology" not in mcm.lower()
