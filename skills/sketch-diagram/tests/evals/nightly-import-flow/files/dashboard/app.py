"""The internal dashboard: yesterday's totals, and the model's summary."""
import pathlib
import sqlite3

from flask import Flask, render_template_string

app = Flask(__name__)
PAGE = "<h1>Orders</h1><p>{{ count }} orders, {{ total }} in all</p><pre>{{ summary }}</pre>"


@app.route("/")
def index():
    count, total = sqlite3.connect("data/orders.db").execute(
        "select count(*), coalesce(sum(total), 0) from orders where date(placed_at) = date('now', '-1 day')"
    ).fetchone()
    summary = pathlib.Path("reports/daily.md").read_text()
    return render_template_string(PAGE, count=count, total=total, summary=summary)
