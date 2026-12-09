"""Run the pipeline once from the command line (used by GitHub Actions).

    python -m app.cli preview     # build stories and slides, post nothing
    python -m app.cli scheduled   # post the current slot unless the Sheet says it is already posted
    python -m app.cli publish     # post now, without the Sheet check

Exits with code 1 if the run failed, so the GitHub Actions run shows as failed.
"""
import argparse
import logging
import sys

from .pipeline.runner import run_pipeline
from .scheduler import scheduled_post


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["preview", "scheduled", "publish"])
    args = parser.parse_args()

    if args.mode == "scheduled":
        run = scheduled_post(trigger="github-actions")
        if run is None:
            print("Nothing to post: the slot is already posted, or it is before 9 AM.")
            return 0
    else:
        run = run_pipeline(args.mode, trigger="github-actions")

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


if __name__ == "__main__":
    sys.exit(main())
