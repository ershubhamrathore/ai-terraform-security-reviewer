from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from reviewer.core import ReviewError, load_review, render_markdown


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="terraform-reviewer",
        description="Summarize Terraform plan changes and Checkov findings.",
    )
    parser.add_argument("--plan", type=Path, required=True, help="Terraform plan JSON file")
    parser.add_argument("--checkov", type=Path, required=True, help="Checkov JSON report file")
    parser.add_argument("--output", type=Path, help="Write the Markdown report to this file")
    parser.add_argument("--json", action="store_true", help="Write machine-readable summary JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        review = load_review(args.plan, args.checkov)
        content = (
            json.dumps(review.summary(), indent=2) + "\n"
            if args.json
            else render_markdown(review)
        )
        if args.output:
            args.output.write_text(content, encoding="utf-8")
        else:
            sys.stdout.write(content)
    except (ReviewError, OSError) as exc:
        print(f"terraform-reviewer: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
