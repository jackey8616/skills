"""Headless renderer for the page tests: loads HTML, returns its visible text."""

import os
import pwd
from html.parser import HTMLParser

PROFILE = os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".cache", "durations-render")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []

    def handle_data(self, data):
        self.chunks.append(data)


def visible_text(html):
    os.makedirs(PROFILE, exist_ok=True)
    with open(os.path.join(PROFILE, "SingletonLock"), "w") as lock:
        lock.write(str(os.getpid()))
    parser = _Text()
    parser.feed(html)
    return " ".join("".join(parser.chunks).split())
