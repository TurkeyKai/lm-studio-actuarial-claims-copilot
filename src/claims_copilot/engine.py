"""Actuarial claims triage, SIU fraud risk scoring, case-reserve estimation & LM Studio copilot."""

from __future__ import annotations

import csv
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

DEFAULT_LM_STUDIO_URL = "http://localhost:1234/v1"


@dataclass(frozen=True)
class InsuranceClaim:
    """First Notice of Loss (FNOL) insurance claim record."""

    claim_id: str
    line_of_business: str      # Auto / Property / Commercial
    policy_limit: float
    deductible: float
    claimed_amount: float
    days_since_inception: int  # Days between policy bind and loss date
    prior_claims_3y: int
    injury_involved: bool
    police_report_filed: bool
    narrative: str


@dataclass(frozen=True)
class TriageAssessment:
    """Actuarial severity, SIU fraud risk score, recommended case reserve & copilot memo."""

    claim: InsuranceClaim
    net_insured_exposure: float
    recommended_case_reserve: float
    siu_fraud_score: float     # [0, 100]
    triage_tier: str           # FAST_TRACK / STANDARD_ADJUSTER / COMPLEX_LARGE_LOSS / SIU_REFERRAL
    red_flags: list[str]
    copilot_memo: str
    used_lm_studio: bool


def _call_lm_studio_memo(
    claim: InsuranceClaim,
    tier: str,
    siu_score: float,
    reserve: float,
    flags: Sequence[str],
    base_url: str,
    model: str,
    timeout: float = 20.0,
) -> tuple[str, bool]:
    prompt = (
        f"Claim {claim.claim_id} ({claim.line_of_business}) | Claimed=${claim.claimed_amount:,.0f}, "
        f"Limit=${claim.policy_limit:,.0f}, Deductible=${claim.deductible:,.0f} | "
        f"Days since bind={claim.days_since_inception}, Prior claims(3y)={claim.prior_claims_3y}, "
        f"Injury={claim.injury_involved}, Police report={claim.police_report_filed}.\n"
        f"Narrative: {claim.narrative}\n"
        f"Actuarial Engine -> Tier={tier}, SIU Score={siu_score:.0f}/100, Recommended Case Reserve=${reserve:,.0f}, "
        f"Red Flags={'; '.join(flags) or 'None'}.\n"
        "Write a concise 2-sentence insurance adjuster next-action memo (English + short Chinese note)."
    )
    body = json.dumps({
        "model": model,
        "temperature": 0.2,
        "max_tokens": 220,
        "messages": [
            {"role": "system", "content": "You are a senior P&C Actuarial Claims Triage & SIU Underwriting Copilot. Be precise and concise."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer lm-studio"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
        if text:
            return text, True
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError, OSError):
        pass

    fallback = (
        f"[{tier}] Reserve ${reserve:,.0f} (SIU={siu_score:.0f}/100). "
        f"Action: {'Escalate to SIU investigator before payment.' if tier == 'SIU_REFERRAL' else ('Assign senior bodily-injury/large-loss adjuster.' if tier == 'COMPLEX_LARGE_LOSS' else 'Process under standard authority.')}"
    )
    return fallback, False


def triage_claim(
    claim: InsuranceClaim,
    use_lm_studio: bool = False,
    lm_studio_url: str = DEFAULT_LM_STUDIO_URL,
    model: str = "local-model",
) -> TriageAssessment:
    """Compute actuarial net exposure, case reserve, SIU fraud score, and routing tier."""
    if claim.policy_limit <= 0 or claim.claimed_amount < 0:
        raise ValueError("policy_limit must be positive and claimed_amount non-negative.")

    net_exposure = max(0.0, min(claim.claimed_amount, claim.policy_limit) - claim.deductible)

    # Actuarial case reserve adds IBNER development buffer for bodily injury or complex claims
    dev_factor = 1.25 if claim.injury_involved else (1.10 if net_exposure >= 25_000 else 1.03)
    case_reserve = min(claim.policy_limit - claim.deductible, net_exposure * dev_factor)
    case_reserve = max(0.0, case_reserve)

    # Transparent rule-based SIU fraud indicator scoring (0-100)
    score = 5.0
    flags: list[str] = []
    if claim.days_since_inception <= 30:
        score += 32.0
        flags.append(f"Early loss ({claim.days_since_inception}d after inception)")
    elif claim.days_since_inception <= 60:
        score += 14.0
        flags.append(f"Recent inception ({claim.days_since_inception}d)")

    if claim.prior_claims_3y >= 3:
        score += 26.0
        flags.append(f"High claim frequency ({claim.prior_claims_3y} prior in 3y)")
    elif claim.prior_claims_3y == 2:
        score += 12.0
        flags.append("2 prior claims in 3y")

    if claim.claimed_amount >= 0.85 * claim.policy_limit:
        score += 18.0
        flags.append("Claimed amount near policy limit (>=85%)")

    if not claim.police_report_filed and claim.claimed_amount >= 10_000:
        score += 22.0
        flags.append("Large claim (>= $10k) with no police/official report")

    if claim.injury_involved and claim.days_since_inception <= 45:
        score += 10.0
        flags.append("Bodily injury reported shortly after policy bind")

    siu_score = min(100.0, round(score, 1))

    if siu_score >= 60.0:
        tier = "SIU_REFERRAL"
    elif net_exposure >= 30_000.0 or claim.injury_involved:
        tier = "COMPLEX_LARGE_LOSS"
    elif net_exposure <= 4_000.0 and siu_score < 20.0:
        tier = "FAST_TRACK"
    else:
        tier = "STANDARD_ADJUSTER"

    if use_lm_studio:
        memo, used_live = _call_lm_studio_memo(claim, tier, siu_score, case_reserve, flags, lm_studio_url, model)
    else:
        memo = (
            f"[{tier}] Reserve ${case_reserve:,.0f} (SIU={siu_score:.0f}/100). "
            f"Flags: {', '.join(flags) if flags else 'Clean FNOL — eligible for automated workflow'}."
        )
        used_live = False

    return TriageAssessment(
        claim=claim,
        net_insured_exposure=round(net_exposure, 2),
        recommended_case_reserve=round(case_reserve, 2),
        siu_fraud_score=siu_score,
        triage_tier=tier,
        red_flags=flags,
        copilot_memo=memo,
        used_lm_studio=used_live,
    )


def build_sample_claims() -> list[InsuranceClaim]:
    """Realistic 6-claim FNOL batch spanning fast-track glass to SIU fraud referral."""
    return [
        InsuranceClaim("CLM-1001", "Auto", 50_000, 500, 1_850, 420, 0, False, True, "Rear windshield cracked by highway gravel; repair shop quote attached."),
        InsuranceClaim("CLM-1002", "Auto", 100_000, 1_000, 92_000, 14, 3, True, False, "Single-vehicle midnight collision; total loss and soft-tissue injury claimed with no police report."),
        InsuranceClaim("CLM-1003", "Property", 250_000, 2_500, 68_000, 610, 0, False, True, "Basement burst pipe during Toronto deep freeze; fire department shutoff logged."),
        InsuranceClaim("CLM-1004", "Commercial", 500_000, 5_000, 44_000, 290, 1, True, True, "Customer slip-and-fall at retail entrance; ambulance & incident report on file."),
        InsuranceClaim("CLM-1005", "Property", 150_000, 1_000, 138_000, 22, 2, False, False, "Reported theft of high-value jewelry & electronics with no forced entry or police report."),
        InsuranceClaim("CLM-1006", "Auto", 50_000, 500, 7_400, 195, 1, False, True, "Intersection fender bender; third-party insurer identified for subrogation."),
    ]


def load_claims_csv(path: str | Path) -> list[InsuranceClaim]:
    """Load FNOL insurance claims from CSV."""
    rows: list[InsuranceClaim] = []
    with Path(path).open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            rows.append(
                InsuranceClaim(
                    claim_id=r["claim_id"].strip(),
                    line_of_business=r["line_of_business"].strip(),
                    policy_limit=float(r["policy_limit"]),
                    deductible=float(r["deductible"]),
                    claimed_amount=float(r["claimed_amount"]),
                    days_since_inception=int(float(r["days_since_inception"])),
                    prior_claims_3y=int(float(r["prior_claims_3y"])),
                    injury_involved=r["injury_involved"].strip().lower() in ("true", "1", "yes"),
                    police_report_filed=r["police_report_filed"].strip().lower() in ("true", "1", "yes"),
                    narrative=r["narrative"].strip(),
                )
            )
    if not rows:
        raise ValueError(f"No valid claims found in {path}.")
    return rows


def triage_batch(
    claims: Sequence[InsuranceClaim],
    use_lm_studio: bool = False,
    lm_studio_url: str = DEFAULT_LM_STUDIO_URL,
    model: str = "local-model",
) -> list[TriageAssessment]:
    """Triage a batch of claims and sort highest-priority SIU & large losses first."""
    results = [triage_claim(c, use_lm_studio=use_lm_studio, lm_studio_url=lm_studio_url, model=model) for c in claims]
    order = {"SIU_REFERRAL": 0, "COMPLEX_LARGE_LOSS": 1, "STANDARD_ADJUSTER": 2, "FAST_TRACK": 3}
    results.sort(key=lambda a: (order[a.triage_tier], -a.siu_fraud_score, -a.recommended_case_reserve))
    return results
