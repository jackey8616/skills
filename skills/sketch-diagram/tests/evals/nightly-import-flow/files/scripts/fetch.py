"""Print the shop's orders since a date as CSV."""
import argparse
import csv
import datetime
import json
import sys
import urllib.request

API = "https://shop.example.com/api/orders"


def since(value):
    if value == "yesterday":
        return (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    return value


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--since", required=True)
    args = p.parse_args()
    with urllib.request.urlopen(f"{API}?since={since(args.since)}") as r:
        orders = json.load(r)["orders"]
    w = csv.DictWriter(sys.stdout, fieldnames=["id", "email", "total", "placed_at"])
    w.writeheader()
    for o in orders:
        w.writerow({k: o.get(k, "") for k in w.fieldnames})


if __name__ == "__main__":
    main()
