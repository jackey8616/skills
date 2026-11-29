"""Starts the renderer process for the page tests and returns the visible text."""

import subprocess
import sys


def visible_text(html):
    done = subprocess.run(
        [sys.executable, "-m", "tests.renderer"],
        input=html, capture_output=True, text=True, check=True,
    )
    return done.stdout.strip()
