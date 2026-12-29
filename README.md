# LM Studio Actuarial Claims Triage & SIU Copilot

[![CI](https://github.com/TurkeyKai/lm-studio-actuarial-claims-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/TurkeyKai/lm-studio-actuarial-claims-copilot/actions/workflows/ci.yml)
[![LM Studio Local](https://img.shields.io/badge/LM%20Studio-localhost%3A1234-c2410c.svg)](src/claims_copilot/engine.py)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero-15803d.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-orange.svg)](LICENSE)

> **Privacy-First InsurTech Claims Triage, Case Reserve Estimator & Local LM Studio Copilot (English + 中文详解)**  
> Because insurance First Notice of Loss (FNOL) narratives contain sensitive policyholder PII/PHI, insurers cannot casually paste claims into public cloud LLMs. This zero-dependency Python engine pairs **deterministic actuarial reserve & SIU fraud scoring** with **100% local LM Studio (`http://localhost:1234/v1`)** so a local Mac/PC LLM drafts adjuster memos privately — with warm editorial SVG triage dashboards and graceful offline fallback.  
> 保险理赔报案（FNOL）包含大量客户隐私，无法随意上传公有云大模型。本项目零第三方依赖结合**精算理赔准备金估算 + SIU 反欺诈红旗评分**与 **本地 LM Studio 大模型（数据 100% 不出本机）**，自动完成理赔分级（快速理赔 / 标准定损 / 大案伤残 / SIU 欺诈移交）并生成暖色调 SVG 看板。

---

## 1. Step-by-Step LM Studio Setup on Mac/PC | 本地 LM Studio 搭建步骤

1. **Step 1 — Load a Local Model in LM Studio**:  
   Download & open **LM Studio** → download a fast local instruct model (`Qwen2.5-7B-Instruct` or `Llama-3.1-8B-Instruct`).
2. **Step 2 — Start the Local OpenAI-Compatible Server**:  
   Go to the **Developer / Local Server** tab → verify port `1234` → click **Start Server** (`http://localhost:1234/v1`).
3. **Step 3 — Run Claims Triage with Local AI Memos**:
   ```bash
   PYTHONPATH=src python3 -m claims_copilot \
     --lm-studio --lm-studio-url http://localhost:1234/v1 --model local-model \
     --report docs/sample_claims_triage.html
   ```
   *(Works offline too: omit `--lm-studio` or run with LM Studio closed to use deterministic actuarial memos!)*

---

## 2. Actuarial Triage Logic | 精算分级与准备金逻辑

- **Net Insured Exposure**: $\max(0,\ \min(\text{Claimed}, \text{Limit}) - \text{Deductible})$
- **IBNER Case Reserve Buffer**: Applies a `+25%` development buffer for bodily-injury claims, `+10%` for large property losses (`>=$25k`), and `+3%` for routine claims (capped at net policy limit).
- **SIU Fraud Risk Score (0–100)**: Scores early loss after bind (`<=30d`), prior 3-year claim frequency, near-limit claim ratio (`>=85%`), and missing police report on claims `>=$10k`.
- **4 Routing Tiers**: `SIU_REFERRAL` (`score >= 60`) · `COMPLEX_LARGE_LOSS` (injury or `>=$30k`) · `FAST_TRACK` (`<=$4k` & clean) · `STANDARD_ADJUSTER`.

---

## 3. Run Tests & Custom CSV | 运行测试与自定义 CSV

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m claims_copilot --csv my_fnol_claims.csv --lm-studio --report docs/my_triage.html
```
