"""CLI entrypoint for LM Studio Actuarial Claims Triage Copilot."""

from __future__ import annotations

import argparse
from typing import Sequence

from .engine import DEFAULT_LM_STUDIO_URL, build_sample_claims, load_claims_csv, triage_batch
from .report import render_triage_report_html


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="claims-copilot",
        description="Zero-dependency Actuarial Claims Triage & Local LM Studio Copilot.",
    )
    parser.add_argument("--csv", default=None, help="Optional FNOL claims CSV path")
    parser.add_argument("--lm-studio", action="store_true", help="Use local LM Studio server for adjuster memos")
    parser.add_argument("--lm-studio-url", default=DEFAULT_LM_STUDIO_URL, help="LM Studio OpenAI-compatible base URL")
    parser.add_argument("--model", default="local-model", help="Loaded LM Studio model ID")
    parser.add_argument("--report", default=None, help="Output path for warm SVG HTML triage dashboard")
    args = parser.parse_args(argv)

    claims = load_claims_csv(args.csv) if args.csv else build_sample_claims()
    results = triage_batch(claims, use_lm_studio=args.lm_studio, lm_studio_url=args.lm_studio_url, model=args.model)
    print(f"=== Actuarial Claims Triage ({len(results)} FNOL claims) ===")
    for r in results:
        print(
            f"  {r.claim.claim_id:8s} | Reserve=${r.recommended_case_reserve:9,.0f} | "
            f"SIU={r.siu_fraud_score:4.0f}/100 | {r.triage_tier:18s} | {r.copilot_memo[:70]}"
        )
    if args.report:
        render_triage_report_html(results, args.report)
        print(f"Saved HTML report to {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
