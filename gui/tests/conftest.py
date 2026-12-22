"""A failed GUI callback opens report_gui_error's error dialog, which waits for a click and hangs an unattended test
run. Make that dialog return at once; the trace still goes to the GUI's error log and the test fails on its own."""
import pytest


@pytest.fixture(autouse=True)
def _no_blocking_error_dialog(monkeypatch):
    from tkinter import messagebox
    monkeypatch.setattr(messagebox, "showerror", lambda *a, **k: "ok")
