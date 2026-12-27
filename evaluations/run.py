from __future__ import annotations

import argparse
import asyncio
import json

from evaluations.runner import run_evaluation


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Twiggy Genie end-to-end intent evaluation.")
    parser.add_argument("--limit", type=int, default=40, help="Number of sample intents to execute.")
    parser.add_argument(
        "--output",
        type=str,
        default="evaluations/latest_report.json",
        help="Path to write JSON evaluation report.",
    )
    args = parser.parse_args()

    report = asyncio.run(run_evaluation(limit=args.limit, output_path=args.output))
    summary = {k: v for k, v in report.items() if k not in {"results", "failures"}}
    print(json.dumps(summary, indent=2))
    if report["failures"]:
        print("\nFailures:")
        for fail in report["failures"]:
            print(f"- Intent #{fail['id']} ({fail['text']}): {fail['reasons']}")


if __name__ == "__main__":
    main()
