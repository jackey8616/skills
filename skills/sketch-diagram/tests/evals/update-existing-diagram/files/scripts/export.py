"""Print the product catalog as JSON."""
import json

import psycopg


def main():
    with psycopg.connect("dbname=shop") as con:
        rows = con.execute("select sku, name, price from products where active").fetchall()
    print(json.dumps([{"sku": s, "name": n, "price": float(p)} for s, n, p in rows]))


if __name__ == "__main__":
    main()
