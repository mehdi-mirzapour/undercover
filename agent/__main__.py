"""Command-line entry point for the UnderCover Agent."""

import argparse
import sys

from agent.main import run, run_queue


def cli(argv: list[str] | None = None) -> int:
    """Run the agent on one claim or every waiting claim in queue order."""
    parser = argparse.ArgumentParser(
        prog="uv run -m agent",
        description="Run the UnderCover Agent on one claim or all waiting claims.",
    )
    parser.add_argument(
        "claim_id",
        nargs="?",
        help="Claim ID (such as CLM-1001). Omit to work the waiting queue.",
    )
    args = parser.parse_args(argv)
    if args.claim_id:
        reply = run(args.claim_id, f"claim-{args.claim_id}")
        print(f"{args.claim_id}: {reply}")
        return 0

    processed = run_queue()
    print(f"Processed {len(processed)} claim(s).")
    return 0


if __name__ == "__main__":
    sys.exit(cli())
