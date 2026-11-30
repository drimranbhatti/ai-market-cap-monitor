import argparse
import logging

from monitor.publish import export
from monitor.research import research


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish-only", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if not args.publish_only:
        research()
    export()


if __name__ == "__main__":
    main()
