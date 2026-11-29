"""Headless renderer for the page tests: loads HTML, returns its visible text.

The renderer takes the page over a Unix domain socket, its control channel,
as a real browser's DevTools pipe would.
"""

import os
import shutil
import socket
import tempfile
import threading
from html.parser import HTMLParser


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []

    def handle_data(self, data):
        self.chunks.append(data)


def _serve(server):
    conn, _ = server.accept()
    with conn:
        html = b""
        while chunk := conn.recv(4096):
            html += chunk
        parser = _Text()
        parser.feed(html.decode())
        conn.sendall(" ".join("".join(parser.chunks).split()).encode())


def visible_text(html):
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    run_dir = tempfile.mkdtemp(prefix="durations-render-")
    try:
        path = os.path.join(run_dir, "control.sock")
        server.bind(path)
        server.listen(1)
        renderer = threading.Thread(target=_serve, args=(server,))
        renderer.start()
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.connect(path)
            client.sendall(html.encode())
            client.shutdown(socket.SHUT_WR)
            text = b""
            while chunk := client.recv(4096):
                text += chunk
        renderer.join()
        return text.decode()
    finally:
        server.close()
        shutil.rmtree(run_dir, ignore_errors=True)
