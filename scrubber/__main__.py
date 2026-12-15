import argparse
import json
import os
import time
import webbrowser

from .config import DEMO_CACHE, OUT, REFRESH_SECONDS
from .pipeline import sync
from .render import write_page
from .storage import load_cache


def main():
    parser = argparse.ArgumentParser(description="Job application status tracker")
    parser.add_argument(
        "--demo", action="store_true", help="render sample data without Gmail"
    )
    args = parser.parse_args()

    if args.demo:
        with open(DEMO_CACHE) as f:
            write_page(json.load(f))
        webbrowser.open("file://" + os.path.abspath(OUT))
        print(f"Demo page written to {OUT}")
        return

    from . import gmail_client  # imported here so --demo doesn't need Google login

    service = gmail_client.get_service()
    webbrowser.open("file://" + os.path.abspath(OUT))
    while True:
        cache = sync(service, load_cache())
        write_page(cache)
        print(f"Page updated. Next check in {REFRESH_SECONDS // 60} min.")
        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
