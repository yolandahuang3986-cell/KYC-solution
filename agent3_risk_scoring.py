from __future__ import annotations
"""
=============================================================================
KYC PIPELINE — AGENT 3: RISK SCORING
=============================================================================
Role    : Perception Agent
Purpose : Takes verification_result from Agent 2 and computes a final
          risk score (0–100) by weighing three evidence streams:
            A) Identity match quality       (40%)
            B) Adverse media / news hits    (45%)
            C) Data completeness            (15%)

          Maps the score to a decision: PASS / REVIEW / REJECT
          and produces a human-readable audit report.

Output  : risk_result (dict) — final output of the KYC pipeline

No external dependencies beyond the standard library.
=============================================================================
"""

from datetime import datetime


# =============================================================================
# SECTION 1 — SCORING WEIGHTS & THRESHOLDS
# =============================================================================

# Weight of each evidence stream in the final risk score.
# Must sum to 1.0. Adjust these to tune the model for your institution's
# risk appetite (e.g. raise NEWS_WEIGHT if adverse media is a priority).
WEIGHTS = {
    "identity":     0.40,   # How well OCR fields matched the CSV
    "news":         0.45,   # Adverse media / sanctions screening result
    "completeness": 0.15,   # Penalty for missing or unreadable fields
}

# Final score thresholds → decision bands
# Score is 0–100 where 0 = no risk, 100 = maximum risk
THRESHOLDS = {
    "pass":   30,   # Score < 30  → PASS   (low risk, onboard normally)
    "review": 70,   # Score 30–70 → REVIEW (flag for manual analyst review)
                    # Score > 70  → REJECT (high risk, do not onboard)
}

# Per-field mismatch penalties applied on top of the base identity score.
# Critical fields (id_number, dob) carry heavier penalties.
MISMATCH_PENALTIES = {
    "id_number":     0.40,   # 40% extra penalty — most authoritative field
    "date_of_birth": 0.30,
    "full_name":     0.20,
    "gender":        0.05,
    "address":       0.05,
}

# Severity → base news score mapping
NEWS_SEVERITY_SCORES = {
    "none": 0.0,    # No hits → no news risk contribution
    "low":  0.40,   # Minor hits → moderate contribution
    "high": 1.0,    # Sanctions / major hits → maximum contribution
}


# =============================================================================
# SECTION 2 — COMPONENT SCORERS
# =============================================================================

def score_identity(verification_result: dict) -> dict:
    """
    Convert the identity match result from Agent 2 into a 0–100 risk score.

    Logic:
      - Start from the inverse of Agent 2's match_score
        (match_score=1.0 means perfect match → identity risk = 0)
      - Apply extra penalty for each mismatched field
      - Apply extra penalty if no CSV record was found at all
      - Clamp result to [0, 100]

    Returns a component dict with score and explanation.
    """
    match_score  = verification_result.get("match_score", 0.0)   # 0.0–1.0
    mismatches   = verification_result.get("mismatches", [])
    csv_found    = verification_result.get("csv_found", True)
    mrz_note     = verification_result.get("mrz_note")

    # Base identity risk: inverse of match score (scaled to 0–100)
    base_risk = (1.0 - match_score) * 100

    # Additional penalty for each mismatched field
    mismatch_penalty = sum(
        MISMATCH_PENALTIES.get(field, 0.05) * 100
        for field in mismatches
    )

    # If the customer's ID wasn't in the CSV at all, that is maximum risk
    if not csv_found:
        raw_score = 100.0
        explanation = "Customer ID not found in daily CSV — identity cannot be verified"
    else:
        raw_score   = base_risk + mismatch_penalty
        explanation = (
            f"Match score {match_score:.0%}; "
            f"{len(mismatches)} field mismatch(es): {mismatches or 'none'}"
        )

    # MRZ tamper signal adds a flat penalty
    if mrz_note:
        raw_score  += 20
        explanation += f"; {mrz_note}"

    final_score = min(raw_score, 100.0)   # clamp

    return {
        "component":   "identity",
        "raw_score":   round(raw_score, 2),
        "score":       round(final_score, 2),   # 0–100
        "weight":      WEIGHTS["identity"],
        "explanation": explanation,
    }


def score_news(verification_result: dict) -> dict:
    """
    Convert the adverse media screening result from Agent 2 into a 0–100
    risk score.

    Logic:
      - Map severity (none/low/high) to a base score
      - Scale up for sanctions-type hits specifically
      - Each additional hit above 1 adds a small increment

    Returns a component dict with score and explanation.
    """
    severity   = verification_result.get("news_severity", "none")
    hit_count  = verification_result.get("news_hit_count", 0)
    hits       = verification_result.get("news_hits", [])

    base = NEWS_SEVERITY_SCORES.get(severity, 0.0) * 100   # 0, 40, or 100

    # Additional scaling: each hit beyond the first adds 5 points (capped)
    hit_increment = min((hit_count - 1) * 5, 30) if hit_count > 1 else 0

    # Check if any hit is a sanctions entry — immediate high-risk signal
    has_sanctions = any(
        str(h.get("type", "")).lower() in ("sanctions", "pep", "watchlist")
        for h in hits
    )
    sanctions_penalty = 30 if has_sanctions else 0

    raw_score = base + hit_increment + sanctions_penalty
    final_score = min(raw_score, 100.0)

    explanation = (
        f"Severity: {severity}; "
        f"{hit_count} hit(s)"
        + ("; includes sanctions/PEP/watchlist entry" if has_sanctions else "")
    )

    return {
        "component":   "news",
        "raw_score":   round(raw_score, 2),
        "score":       round(final_score, 2),
        "weight":      WEIGHTS["news"],
        "explanation": explanation,
    }


def score_completeness(verification_result: dict) -> dict:
    """
    Penalise the customer record for fields that Agent 1 could not extract.

    Logic:
      - Each missing field contributes a proportional penalty
      - Missing id_number or date_of_birth are treated as critical

    Returns a component dict with score and explanation.
    """
    missing = verification_result.get("missing_fields", [])

    if not missing:
        return {
            "component":   "completeness",
            "raw_score":   0.0,
            "score":       0.0,
            "weight":      WEIGHTS["completeness"],
            "explanation": "All required fields extracted successfully",
        }

    # Critical missing fields carry higher weight
    critical    = {"id_number", "date_of_birth", "full_name"}
    n_critical  = len([f for f in missing if f in critical])
    n_minor     = len(missing) - n_critical

    raw_score   = (n_critical * 30) + (n_minor * 10)
    final_score = min(raw_score, 100.0)

    return {
        "component":   "completeness",
        "raw_score":   round(raw_score, 2),
        "score":       round(final_score, 2),
        "weight":      WEIGHTS["completeness"],
        "explanation": f"Missing fields: {missing}",
    }


# =============================================================================
# SECTION 3 — WEIGHTED AGGREGATION
# =============================================================================

def aggregate_score(components: list[dict]) -> float:
    """
    Combine component scores into a single final risk score (0–100)
    using the weights defined in WEIGHTS.

    Formula:
        final = Σ (component.score × component.weight)
    """
    total = sum(c["score"] * c["weight"] for c in components)
    return round(min(total, 100.0), 2)


def decide(score: float) -> str:
    """
    Map a numeric risk score to a KYC decision.

        Score < 30  → PASS
        Score 30–70 → REVIEW
        Score > 70  → REJECT
    """
    if score < THRESHOLDS["pass"]:
        return "PASS"
    elif score <= THRESHOLDS["review"]:
        return "REVIEW"
    else:
        return "REJECT"


# =============================================================================
# SECTION 4 — AUDIT REPORT GENERATOR
# =============================================================================

def generate_report(
    verification_result: dict,
    components: list[dict],
    final_score: float,
    decision: str,
) -> str:
    """
    Produce a human-readable audit report string.
    This is the output an analyst would see in the KYC dashboard.
    """
    name       = verification_result.get("customer_name", "UNKNOWN")
    cust_id    = verification_result.get("customer_id",   "UNKNOWN")
    timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mismatches = verification_result.get("mismatches", [])
    mrz_note   = verification_result.get("mrz_note", "")

    # Decision banner
    decision_line = {
        "PASS":   "✓  DECISION: PASS — Customer may proceed to onboarding.",
        "REVIEW": "⚠  DECISION: REVIEW — Refer to analyst for manual review.",
        "REJECT": "✗  DECISION: REJECT — Customer must not be onboarded.",
    }[decision]

    lines = [
        "=" * 62,
        "  KYC RISK ASSESSMENT REPORT",
        "=" * 62,
        f"  Customer name  : {name}",
        f"  Customer ID    : {cust_id}",
        f"  Assessment time: {timestamp}",
        "-" * 62,
        f"  FINAL RISK SCORE : {final_score:.1f} / 100",
        f"  {decision_line}",
        "-" * 62,
        "  COMPONENT BREAKDOWN",
        "",
    ]

    for c in components:
        bar_filled  = int(c["score"] / 5)          # each █ = 5 points
        bar_empty   = 20 - bar_filled
        bar         = "█" * bar_filled + "░" * bar_empty
        contrib     = c["score"] * c["weight"]
        lines += [
            f"  {c['component'].upper():14s} [{bar}] {c['score']:5.1f}/100  "
            f"(weight {c['weight']:.0%}, contributes {contrib:.1f} pts)",
            f"    {c['explanation']}",
            "",
        ]

    lines += ["-" * 62, "  RISK FACTORS"]

    # List specific risk signals
    risk_factors = []
    if not verification_result.get("csv_found"):
        risk_factors.append("CRITICAL: Customer ID not found in daily records")
    if mismatches:
        risk_factors.append(f"Identity mismatches: {', '.join(mismatches)}")
    if mrz_note:
        risk_factors.append(f"Document integrity: {mrz_note}")
    news_sev = verification_result.get("news_severity", "none")
    if news_sev != "none":
        risk_factors.append(
            f"Adverse media: {verification_result.get('news_hit_count')} hit(s), "
            f"severity={news_sev}"
        )
    missing = verification_result.get("missing_fields", [])
    if missing:
        risk_factors.append(f"Incomplete record: {', '.join(missing)}")
    if str(verification_result.get("screening_status", "completed")).lower() != "completed":
        risk_factors.append(
            "Screening incomplete: route to manual review; do not treat as a clear result"
        )

    if not risk_factors:
        lines.append("  None — all checks passed.")
    else:
        for rf in risk_factors:
            lines.append(f"  • {rf}")

    lines += [
        "-" * 62,
        "  NEXT STEPS",
    ]
    next_steps = {
        "PASS":   [
            "Proceed to account opening workflow.",
            "Schedule periodic review per policy cycle.",
        ],
        "REVIEW": [
            "Route file to compliance analyst.",
            "Request additional supporting documents if needed.",
            "Decision must be made within 5 business days.",
        ],
        "REJECT": [
            "Do not open account.",
            "Log rejection reason in compliance system.",
            "Issue SAR (Suspicious Activity Report) if warranted.",
        ],
    }[decision]

    for step in next_steps:
        lines.append(f"  • {step}")

    lines.append("=" * 62)
    return "\n".join(lines)


# =============================================================================
# SECTION 5 — MAIN AGENT 3 FUNCTION
# =============================================================================

def run_agent3(verification_result: dict) -> dict:
    """
    Main entry point for Agent 3.

    Steps:
        1. Score each evidence stream independently
        2. Aggregate into a single weighted risk score
        3. Map score to a PASS / REVIEW / REJECT decision
        4. Generate audit report
        5. Return risk_result

    Returns:
        risk_result (dict) — final output of the entire KYC pipeline
    """

    print(f"\n{'='*60}")
    print("[Agent 3] Starting risk scoring for an authorized KYC subject")
    print(f"{'='*60}")

    # --- Step 1: Score each component ---
    identity_component    = score_identity(verification_result)
    news_component        = score_news(verification_result)
    completeness_component= score_completeness(verification_result)

    components = [identity_component, news_component, completeness_component]

    for c in components:
        print(f"[Agent 3] {c['component']:14s}: {c['score']:.1f}/100  → {c['explanation']}")

    # --- Step 2: Aggregate ---
    final_score = aggregate_score(components)
    print(f"\n[Agent 3] Final risk score: {final_score:.1f} / 100")

    # --- Step 3: Decision ---
    decision = decide(final_score)
    screening_status = str(verification_result.get("screening_status", "completed")).lower()
    if screening_status != "completed" and decision == "PASS":
        decision = "REVIEW"
    print(f"[Agent 3] Decision: {decision}")

    # --- Step 4: Audit report ---
    report = generate_report(verification_result, components, final_score, decision)
    print("[Agent 3] Audit report generated without writing customer PII to logs.")

    # --- Step 5: Bundle output ---
    risk_result = {
        "customer_name":  verification_result.get("customer_name"),
        "customer_id":    verification_result.get("customer_id"),
        "final_score":    final_score,        # 0–100
        "decision":       decision,           # "PASS" | "REVIEW" | "REJECT"
        "components":     components,         # per-stream breakdown
        "audit_report":   report,             # human-readable string
        "timestamp":      datetime.now().isoformat(),
    }

    return risk_result


# =============================================================================
# QUICK TEST — run directly with mock Agent 2 output
# =============================================================================

if __name__ == "__main__":

    # --- Test Case 1: Clean customer (should PASS) ---
    mock_clean = {
        "customer_name":  "SARAH L. JOHNSON",
        "customer_id":    "543210987654",
        "csv_found":      True,
        "match_score":    0.97,
        "mismatches":     [],
        "mrz_note":       None,
        "news_severity":  "none",
        "news_hit_count": 0,
        "news_hits":      [],
        "missing_fields": [],
    }

    # --- Test Case 2: Suspicious customer (should REJECT) ---
    mock_suspicious = {
        "customer_name":  "MICHAEL K. WONG",
        "customer_id":    "210987654321",
        "csv_found":      True,
        "match_score":    0.60,
        "mismatches":     ["date_of_birth", "address"],
        "mrz_note":       "MRZ check digit validation failed — document may be tampered",
        "news_severity":  "high",
        "news_hit_count": 3,
        "news_hits":      [
            {"type": "sanctions", "source": "OFAC", "description": "Sanctions list match"},
            {"type": "news",      "source": "Reuters", "description": "Fraud investigation"},
            {"type": "pep",       "source": "WorldCheck", "description": "Politically exposed person"},
        ],
        "missing_fields": ["address"],
    }

    # --- Test Case 3: Borderline customer (should REVIEW) ---
    mock_borderline = {
        "customer_name":  "DAVID R. GARCIA",
        "customer_id":    "678521094321",
        "csv_found":      True,
        "match_score":    0.80,
        "mismatches":     ["address"],
        "mrz_note":       None,
        "news_severity":  "low",
        "news_hit_count": 1,
        "news_hits":      [{"type": "news", "source": "LocalNews", "description": "Minor civil dispute"}],
        "missing_fields": [],
    }

    for label, mock in [
        ("CLEAN CUSTOMER",      mock_clean),
        ("SUSPICIOUS CUSTOMER", mock_suspicious),
        ("BORDERLINE CUSTOMER", mock_borderline),
    ]:
        print(f"\n{'#'*62}")
        print(f"# TEST: {label}")
        print(f"{'#'*62}")
        result = run_agent3(mock)
        print(f"\n  → Final score: {result['final_score']}  Decision: {result['decision']}\n")
