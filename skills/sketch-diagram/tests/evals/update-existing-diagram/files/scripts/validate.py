"""Exit 1, so nothing is uploaded, if the catalog is empty or has a product with no price."""
import json
import sys


def main(path):
    items = json.load(open(path))
    if not items:
        sys.exit("validate.py: the catalog is empty")
    missing = [i["sku"] for i in items if i.get("price") in (None, 0)]
    if missing:
        sys.exit(f"validate.py: no price for {', '.join(missing)}")


if __name__ == "__main__":
    main(sys.argv[1])
