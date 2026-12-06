"""python3 cli.py A B: prints A / B."""
import sys

from calc import divide


def main(argv):
    try:
        a, b = (float(x) for x in argv)
    except ValueError:
        print("usage: cli.py A B, two numbers", file=sys.stderr)
        return 2
    try:
        print(divide(a, b))
    except ZeroDivisionError:
        print("error: cannot divide by zero", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
