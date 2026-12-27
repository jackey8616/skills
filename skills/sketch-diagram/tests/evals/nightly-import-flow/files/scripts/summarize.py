"""Ask a model for a short Markdown summary of yesterday's orders."""
import sqlite3
import sys

import anthropic

PROMPT = "Summarize these orders for the morning stand-up in five bullet points:\n\n{rows}"


def main(db):
    rows = sqlite3.connect(db).execute(
        "select id, total, placed_at from orders where date(placed_at) = date('now', '-1 day')"
    ).fetchall()
    client = anthropic.Anthropic()
    reply = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=600,
        messages=[{"role": "user", "content": PROMPT.format(rows=rows)}],
    )
    print(reply.content[0].text)


if __name__ == "__main__":
    main(sys.argv[1])
