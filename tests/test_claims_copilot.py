"""Unit tests for LM Studio Actuarial Claims Triage & SIU Copilot."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import urllib.error

from claims_copilot import (
    InsuranceClaim,
    build_sample_claims,
    load_claims_csv,
    render_triage_report_html,
    triage_batch,
    triage_claim,
)


class TestClaimsCopilot(unittest.TestCase):
    def test_clean_small_claim_routes_to_fast_track(self) -> None:
        c = InsuranceClaim("CLM-1", "Auto", 50_000, 500, 1_800, 400, 0, False, True, "Cracked glass")
        res = triage_claim(c)
        self.assertEqual(res.triage_tier, "FAST_TRACK")
        self.assertLess(res.siu_fraud_score, 20.0)
        self.assertAlmostEqual(res.net_insured_exposure, 1300.0)

    def test_high_risk_early_loss_without_police_report_routes_to_siu(self) -> None:
        c = InsuranceClaim("CLM-2", "Auto", 100_000, 1_000, 92_000, 14, 3, True, False, "Midnight total loss")
        res = triage_claim(c)
        self.assertEqual(res.triage_tier, "SIU_REFERRAL")
        self.assertGreaterEqual(res.siu_fraud_score, 60.0)
        self.assertGreaterEqual(len(res.red_flags), 3)

    def test_injury_claim_adds_ibner_reserve_development_buffer(self) -> None:
        base = InsuranceClaim("CLM-3", "Auto", 200_000, 1_000, 21_000, 300, 0, False, True, "Property only")
        inj = InsuranceClaim("CLM-4", "Auto", 200_000, 1_000, 21_000, 300, 0, True, True, "Bodily injury")
        self.assertGreater(triage_claim(inj).recommended_case_reserve, triage_claim(base).recommended_case_reserve)

    def test_batch_ranking_places_siu_ahead_of_fast_track(self) -> None:
        res = triage_batch(build_sample_claims())
        self.assertEqual(res[0].triage_tier, "SIU_REFERRAL")
        self.assertEqual(res[-1].triage_tier, "FAST_TRACK")

    def test_lm_studio_live_mock_and_offline_fallback(self) -> None:
        c = build_sample_claims()[1]
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            off = triage_claim(c, use_lm_studio=True, lm_studio_url="http://localhost:1234/v1")
        self.assertFalse(off.used_lm_studio)
        self.assertIn("SIU_REFERRAL", off.copilot_memo)

        class _Resp(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return None

        payload = json.dumps({"choices": [{"message": {"content": "Hold payout pending SIU EUO interview."}}]}).encode()
        with patch("urllib.request.urlopen", return_value=_Resp(payload)):
            live = triage_claim(c, use_lm_studio=True, lm_studio_url="http://localhost:1234/v1", model="qwen2.5-7b")
        self.assertTrue(live.used_lm_studio)
        self.assertIn("SIU EUO", live.copilot_memo)

    def test_csv_loader_and_warm_svg_dashboard(self) -> None:
        csv_text = (
            "claim_id,line_of_business,policy_limit,deductible,claimed_amount,days_since_inception,prior_claims_3y,injury_involved,police_report_filed,narrative\n"
            "CLM-99,Auto,50000,500,2000,300,0,false,true,Minor bumper dent\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "claims.csv"
            p.write_text(csv_text, encoding="utf-8")
            loaded = load_claims_csv(p)
            res = triage_batch(loaded)
            out = Path(tmp) / "triage.html"
            html = render_triage_report_html(res, out)
            self.assertTrue(out.exists())
            self.assertIn("<svg", html)
            self.assertIn("CLM-99", html)


if __name__ == "__main__":
    unittest.main()
