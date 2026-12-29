"""Warm editorial HTML & inline SVG dashboard for LM Studio Actuarial Claims Copilot."""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Sequence

from .engine import TriageAssessment


def render_triage_report_html(assessments: Sequence[TriageAssessment], output_path: str | Path | None = None) -> str:
    """Render standalone warm editorial claims triage dashboard with SIU risk SVG."""
    tot_res = sum(a.recommended_case_reserve for a in assessments)
    siu_n = sum(1 for a in assessments if a.triage_tier == "SIU_REFERRAL")
    fast_n = sum(1 for a in assessments if a.triage_tier == "FAST_TRACK")
    live_n = sum(1 for a in assessments if a.used_lm_studio)

    row_h = 36
    svg_w = 860
    svg_h = 44 + len(assessments) * row_h + 14
    bars = []
    for idx, a in enumerate(assessments):
        y = 36 + idx * row_h
        w = max(6.0, (a.siu_fraud_score / 100.0) * 520.0)
        col = "#b91c1c" if a.siu_fraud_score >= 60 else ("#d97706" if a.siu_fraud_score >= 30 else "#15803d")
        bars.append(
            f'<text x="12" y="{y + 18}" font-size="12" font-weight="700" fill="#431407">{escape(a.claim.claim_id)}</text>'
            f'<rect x="104" y="{y + 4}" width="{w:.1f}" height="20" rx="6" fill="{col}" opacity="0.88"/>'
            f'<text x="{112 + w:.1f}" y="{y + 18}" font-size="11" fill="#7c2d12">'
            f'SIU {a.siu_fraud_score:.0f}/100 · Reserve ${a.recommended_case_reserve:,.0f} · {a.triage_tier}</text>'
        )

    svg = (
        f'<svg viewBox="0 0 {svg_w} {svg_h}" style="width:100%;height:auto;display:block;'
        f'background:#fffdf9;border:1px solid #f0dfd0;border-radius:12px;">'
        f'<text x="12" y="22" font-size="13" font-weight="700" fill="#7c2d12">'
        f'SIU Fraud Risk Score (0–100) &amp; Actuarial Case Reserve Triage</text>'
        + "".join(bars)
        + "</svg>"
    )

    badges = {
        "SIU_REFERRAL": "background:#fee2e2;color:#991b1b",
        "COMPLEX_LARGE_LOSS": "background:#fef3c7;color:#92400e",
        "STANDARD_ADJUSTER": "background:#ffedd5;color:#9a3412",
        "FAST_TRACK": "background:#dcfce7;color:#166534",
    }
    rows_html = "\n".join(
        f"<tr><td><b>{escape(a.claim.claim_id)}</b><br><span style='font-size:11px;color:#8b6b58'>{escape(a.claim.line_of_business)}</span></td>"
        f"<td>${a.claim.claimed_amount:,.0f}<br><span style='font-size:11px;color:#8b6b58'>Limit ${a.claim.policy_limit:,.0f}</span></td>"
        f"<td><b>${a.recommended_case_reserve:,.0f}</b></td>"
        f"<td>{a.siu_fraud_score:.0f}/100</td>"
        f"<td><span style='padding:3px 8px;border-radius:999px;font-size:11px;font-weight:700;{badges[a.triage_tier]}'>{a.triage_tier}</span></td>"
        f"<td style='font-size:12px;line-height:1.45'>{escape(a.copilot_memo)}</td></tr>"
        for a in assessments
    )

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LM Studio Actuarial Claims Triage &amp; Underwriting Copilot</title>
<style>
body{{margin:0;padding:28px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
background:linear-gradient(155deg,#fdfaf5 0%,#fff4e6 55%,#fae8d0 100%);color:#3d2b1f}}
.wrap{{max-width:1040px;margin:0 auto}}.card{{background:#fffcf8;border:1px solid #efd8c2;border-radius:16px;
padding:20px 22px;margin-bottom:18px;box-shadow:0 8px 24px rgba(124,45,18,.06)}}
h1{{margin:0 0 6px;color:#7c2d12;font-size:26px}}.sub{{color:#785a46;font-size:14px;margin:0 0 14px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:12px}}
.kpi{{background:#fff7ed;border:1px solid #fed7aa;border-radius:12px;padding:12px 14px}}
.kpi .lbl{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#9a3412}}
.kpi .val{{font-size:21px;font-weight:700;color:#431407;margin-top:4px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{text-align:left;padding:9px 8px;border-bottom:1px solid #f2e1d0;vertical-align:top}}
th{{color:#9a3412;font-size:11px;text-transform:uppercase;letter-spacing:.05em}}
</style></head><body><div class="wrap">
<div class="card">
  <h1>LM Studio Actuarial Claims Triage &amp; SIU Copilot</h1>
  <p class="sub">Zero-dependency P&amp;C FNOL Reserve Estimator, SIU Fraud Scoring &amp; Local LM Studio Adjuster Memos · <b>lm-studio-actuarial-claims-copilot</b></p>
  <div class="kpis">
    <div class="kpi"><div class="lbl">Claims Triaged</div><div class="val">{len(assessments)}</div></div>
    <div class="kpi"><div class="lbl">Total Case Reserves</div><div class="val">${tot_res:,.0f}</div></div>
    <div class="kpi"><div class="lbl">SIU Fraud Referrals</div><div class="val">{siu_n}</div></div>
    <div class="kpi"><div class="lbl">Fast-Track Auto-Eligible</div><div class="val">{fast_n}</div></div>
    <div class="kpi"><div class="lbl">LM Studio Live Memos</div><div class="val">{live_n} / {len(assessments)}</div></div>
  </div>
</div>
<div class="card">{svg}</div>
<div class="card">
  <h2 style="margin:0 0 10px;font-size:16px;color:#7c2d12">Prioritized Claims Triage Queue &amp; Copilot Adjuster Notes</h2>
  <table><thead><tr><th>Claim</th><th>Claimed / Limit</th><th>Case Reserve</th><th>SIU Score</th><th>Routing Tier</th><th>Copilot Memo</th></tr></thead>
  <tbody>{rows_html}</tbody></table>
</div></div></body></html>"""

    if output_path is not None:
        p = Path(output_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return html
