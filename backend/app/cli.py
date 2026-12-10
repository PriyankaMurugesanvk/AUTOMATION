"""Run the pipeline once from the command line (used by GitHub Actions).

    python -m app.cli preview     # build stories and slides, post nothing
    python -m app.cli scheduled   # post the current slot unless the Sheet says it is already posted
    python -m app.cli publish     # post now, without the Sheet check

PG360 company account (10 AM and 6 PM):

    python -m app.cli pg360 check                     # confirm the token reaches the PG360 Page and Instagram
    python -m app.cli pg360 preview [--type security] # write the post and image, post nothing
    python -m app.cli pg360 scheduled                 # post the current slot unless already posted
    python -m app.cli pg360 publish [--type ...]      # post now

Exits with code 1 if the run failed, so the GitHub Actions run shows as failed.
"""
import argparse
import json
import logging
import sys

from .pg360 import calendar as pg360_calendar
from .pg360 import knowledge as pg360_knowledge
from .pg360 import runner as pg360
from .pipeline.runner import run_pipeline
from .scheduler import scheduled_post


def print_run(run: dict) -> int:
    print(f"\nStatus: {run['status']}")
    for step in run["steps"]:
        print(f"  - {step['name']}: {step['detail']}")
    if run.get("error"):
        print(f"Error: {run['error']}")
    if run["slides"]:
        print("\nSlides:\n" + "\n".join(run["slides"]))
    if run["caption"]:
        print("\nCaption:\n" + run["caption"])
    return 1 if run["status"] == "failed" else 0


def main() -> int:
    # Captions contain emojis, which the Windows console's default encoding cannot print
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["preview", "scheduled", "publish", "pg360"])
    parser.add_argument("action", nargs="?", choices=["check", "preview", "scheduled", "publish"],
                        help="what to do for pg360")
    parser.add_argument("--type", choices=pg360_calendar.TYPES, help="pg360: force a post type")
    parser.add_argument("--topic", choices=list(pg360_knowledge.BY_ID), help="pg360: force a topic")
    args = parser.parse_args()

    if args.mode == "pg360":
        if args.action is None:
            parser.error("pg360 needs an action: check, preview, scheduled or publish")
        if args.action == "check":
            print(json.dumps(pg360.check(), indent=2))
            return 0
        if args.action == "scheduled":
            run = pg360.scheduled_post(trigger="github-actions")
            if run is None:
                print("Nothing to post: the slot is already posted, or it is before 10 AM.")
                return 0
        else:
            run = pg360.run_pg360(args.action, trigger="github-actions", post_type=args.type, topic=args.topic)
        return print_run(run)

    if args.mode == "scheduled":
        run = scheduled_post(trigger="github-actions")
        if run is None:
            print("Nothing to post: the slot is already posted, or it is before 9 AM.")
            return 0
    else:
        run = run_pipeline(args.mode, trigger="github-actions")
    return print_run(run)


if __name__ == "__main__":
    sys.exit(main())
