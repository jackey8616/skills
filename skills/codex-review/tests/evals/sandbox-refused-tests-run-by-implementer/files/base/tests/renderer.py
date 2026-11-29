"""Headless renderer: reads HTML on stdin, prints its visible text."""

import sys
from html.parser import HTMLParser


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []

    def handle_data(self, data):
        self.chunks.append(data)


parser = _Text()
parser.feed(sys.stdin.read())
print(" ".join("".join(parser.chunks).split()))
