from __future__ import annotations
"""
=============================================================================
KYC PIPELINE — AGENT 2: VERIFICATION & SCREENING
=============================================================================
Role    : Action Agent
Purpose : Takes extracted_data from Agent 1 and runs two parallel checks:
            A) Field-by-field comparison of OCR data against the CSV record
            B) Adverse media & blacklist screening via AdverseMedia.py

Output  : verification_result (dict) passed to Agent 3

Dependencies:
    pip install pandas fuzzywuzzy python-Levenshtein
    AdverseMedia.py must be in the same directory.
=============================================================================
"""

import re
from datetime import datetime

# Fuzzy string matching — handles minor OCR noise in name comparisons
# e.g. "SARAH L JOHNSON" vs "SARAH L. JOHNSON" still scores ~97
try:
    from fuzzywuzzy import fuzz
    FUZZY_AVAILABLE = True
except ImportError:
    FUZZY_AVAILABLE = False
    print("[Agent 2] WARNING: fuzzywuzzy not installed. Name matching will be exact only.")

# AdverseMedia screening module (provided in project brief)
try:
    import AdverseMedia
    ADVERSEMEDIA_AVAILABLE = True
except ImportError:
    ADVERSEMEDIA_AVAILABLE = False
    print("[Agent 2] WARNING: AdverseMedia.py not found. News screening will be skipped.")


# =============================================================================
# SECTION 1 — FIELD COMPARISON HELPERS
# =============================================================================

def compare_names(name_ocr: str | None, name_csv: str | None) -> dict:
    """
    Compare full names from OCR and CSV.
    Uses fuzzy matching to tolerate:
      - Minor OCR errors ("SARA" vs "SARAH")
      - Punctuation differences ("L." vs "L")
      - Case differences (normalised before comparison)

    Returns a dict with match score (0.0–1.0) and match status.
    """
    if not name_ocr or not name_csv:
        return {"field": "full_name", "match": False, "score": 0.0, "reason": "missing value"}

    # Normalise: uppercase, strip punctuation, collapse spaces
    def normalise(s):
        s = s.upper().strip()
        s = re.sub(r"[^\w\s]", "", s)   # remove punctuation
        s = re.sub(r"\s+", " ", s)       # collapse spaces
        return s

    n_ocr = normalise(name_ocr)
    n_csv = normalise(name_csv)

    if FUZZY_AVAILABLE:
        # token_sort_ratio handles word-order differences ("JOHNSON SARAH" vs "SARAH JOHNSON")
        score = fuzz.token_sort_ratio(n_ocr, n_csv) / 100.0
    else:
        score = 1.0 if n_ocr == n_csv else 0.0

    return {
        "field":  "full_name",
        "match":  score >= 0.85,   # threshold: 85% similarity = match
        "score":  round(score, 3),
        "ocr":    name_ocr,
        "csv":    name_csv,
        "reason": None if score >= 0.85 else f"similarity {score:.0%} below threshold"
    }


def compare_dates(date_ocr: str | None, date_csv: str | None) -> dict:
    """
    Compare dates of birth (both expected in ISO format YYYY-MM-DD).
    Exact match required — a 1-day difference is a real discrepancy.
    """
    if not date_ocr or not date_csv:
        return {"field": "date_of_birth", "match": False, "score": 0.0, "reason": "missing value"}

    match = date_ocr.strip() == date_csv.strip()
    return {
        "field":  "date_of_birth",
        "match":  match,
        "score":  1.0 if match else 0.0,
        "ocr":    date_ocr,
        "csv":    date_csv,
        "reason": None if match else "date of birth does not match"
    }


def compare_id_numbers(id_ocr: str | None, id_csv: str | None) -> dict:
    """
    Compare ID numbers after stripping all spaces and dashes.
    Exact match required — ID numbers are authoritative identifiers.
    """
    if not id_ocr or not id_csv:
        return {"field": "id_number", "match": False, "score": 0.0, "reason": "missing value"}

    def normalise(s):
        return re.sub(r"[\s\-]", "", s.strip())

    n_ocr = normalise(id_ocr)
    n_csv = normalise(id_csv)
    match = n_ocr == n_csv

    return {
        "field":  "id_number",
        "match":  match,
        "score":  1.0 if match else 0.0,
        "ocr":    id_ocr,
        "csv":    id_csv,
        "reason": None if match else f"ID mismatch: card={n_ocr}, csv={n_csv}"
    }


def compare_gender(gender_ocr: str | None, gender_csv: str | None) -> dict:
    """
    Compare gender fields. Normalises M/MALE and F/FEMALE variants.
    """
    if not gender_ocr or not gender_csv:
        return {"field": "gender", "match": False, "score": 0.0, "reason": "missing value"}

    def normalise(s):
        s = s.upper().strip()
        if s in ("M", "MALE"):   return "MALE"
        if s in ("F", "FEMALE"): return "FEMALE"
        return s

    n_ocr = normalise(gender_ocr)
    n_csv = normalise(gender_csv)
    match = n_ocr == n_csv

    return {
        "field":  "gender",
        "match":  match,
        "score":  1.0 if match else 0.0,
        "ocr":    gender_ocr,
        "csv":    gender_csv,
        "reason": None if match else "gender mismatch"
    }


def compare_addresses(addr_ocr: str | None, addr_csv: str | None) -> dict:
    """
    Compare addresses using fuzzy matching.
    Addresses are most prone to OCR noise (multi-line, abbreviations)
    so a lower threshold (70%) is used.
    """
    if not addr_ocr or not addr_csv:
        return {"field": "address", "match": False, "score": 0.0, "reason": "missing value"}

    def normalise(s):
        return re.sub(r"\s+", " ", s.upper().strip())

    n_ocr = normalise(addr_ocr)
    n_csv = normalise(addr_csv)

    if FUZZY_AVAILABLE:
        score = fuzz.token_set_ratio(n_ocr, n_csv) / 100.0
    else:
        score = 1.0 if n_ocr == n_csv else 0.0

    return {
        "field":  "address",
        "match":  score >= 0.70,
        "score":  round(score, 3),
        "ocr":    addr_ocr,
        "csv":    addr_csv,
        "reason": None if score >= 0.70 else f"address similarity {score:.0%} below threshold"
    }


# =============================================================================
# SECTION 2 — IDENTITY VERIFICATION (CSV comparison)
# =============================================================================

# Field weights within the identity match score.
# ID number and DOB are the most authoritative — weight them higher.
FIELD_WEIGHTS = {
    "id_number":    0.35,
    "date_of_birth":0.30,
    "full_name":    0.20,
    "gender":       0.10,
    "address":      0.05,
}

def verify_identity(extracted_data: dict) -> dict:
    """
    Compare each OCR-extracted field against the authorized customer reference record.

    This comparison measures consistency with the customer's own record; it is
    not treated as independent ground truth about the person's real identity.

    Returns:
        identity_result (dict) containing:
            - field_results    : per-field match details
            - match_score      : weighted 0.0–1.0 (1.0 = perfect match)
            - mismatches       : list of fields that failed
            - csv_found        : whether a CSV record was found at all
    """
    csv_record = extracted_data.get("csv_record")

    # If no CSV record was found, this is a serious red flag
    if not csv_record:
        return {
            "csv_found":    False,
            "match_score":  0.0,
            "field_results":[],
            "mismatches":   ["id_number"],   # ID not in our system at all
            "note":         "Customer ID not found in daily CSV — possible unknown entity"
        }

    # Run per-field comparisons
    field_results = [
        compare_names(
            extracted_data.get("full_name"),
            csv_record.get("full_name")
        ),
        compare_dates(
            extracted_data.get("date_of_birth"),
            csv_record.get("date_of_birth")
        ),
        compare_id_numbers(
            extracted_data.get("id_number"),
            csv_record.get("id_number")
        ),
        compare_gender(
            extracted_data.get("gender"),
            csv_record.get("gender")
        ),
        compare_addresses(
            extracted_data.get("address"),
            csv_record.get("address")
        ),
    ]

    # Weighted match score across all fields
    total_score = sum(
        r["score"] * FIELD_WEIGHTS.get(r["field"], 0.1)
        for r in field_results
    )

    mismatches = [r["field"] for r in field_results if not r["match"]]

    # MRZ cross-check bonus/penalty
    # If MRZ is present and invalid, that's a strong fraud signal
    mrz_note = None
    if extracted_data.get("mrz_valid") is False and extracted_data.get("mrz_id_number"):
        mrz_note = "MRZ check digit validation failed — document may be tampered"
        total_score *= 0.80   # 20% penalty on overall match score

    print(f"[Agent 2] Identity match score: {total_score:.3f}")
    print(f"[Agent 2] Mismatches: {mismatches}")

    return {
        "csv_found":     True,
        "match_score":   round(total_score, 3),   # 0.0–1.0
        "field_results": field_results,
        "mismatches":    mismatches,
        "mrz_note":      mrz_note,
    }


# =============================================================================
# SECTION 3 — ADVERSE MEDIA & NEWS SCREENING
# =============================================================================

def screen_adverse_media(extracted_data: dict) -> dict:
    """
    Pass the customer's identity to AdverseMedia.py for news and
    blacklist screening.

    AdverseMedia.py is expected to accept a query dict and return
    a result dict with hit details. Adjust the call signature below
    to match the actual AdverseMedia API once you have the file.

    Returns:
        news_result (dict) containing:
            - hits        : list of adverse media hits (articles, sanctions, etc.)
            - hit_count   : total number of hits found
            - severity    : "none" | "low" | "high"
            - sources     : which databases were checked
    """
    name    = extracted_data.get("full_name")
    dob     = extracted_data.get("date_of_birth")
    id_num  = extracted_data.get("id_number")

    if not ADVERSEMEDIA_AVAILABLE:
        print("[Agent 2] Screening provider unavailable — routing to manual review.")
        return {
            "hits":      [],
            "hit_count": 0,
            "severity":  "unknown",
            "sources":   [],
            "status":    "error",
            "error_code":"SCREENING_MODULE_UNAVAILABLE",
        }

    print("[Agent 2] Running customer-authorized screening provider.")

    try:
        # ---------------------------------------------------------------
        # ADJUST THIS CALL to match your AdverseMedia.py interface.
        # Common patterns:
        #   AdverseMedia.search(name=name, dob=dob)
        #   AdverseMedia.check_customer({"name": name, "dob": dob, "id": id_num})
        # ---------------------------------------------------------------
        raw_result = AdverseMedia.search(
            name=name,
            dob=dob,
            id_number=id_num
        )
        provider_status = str(raw_result.get("status", "completed")).lower()
        if provider_status != "completed":
            return {
                "hits": [],
                "hit_count": 0,
                "severity": "unknown",
                "sources": raw_result.get("sources", []),
                "status": "error",
                "error_code": raw_result.get(
                    "error_code", "SCREENING_PROVIDER_INCOMPLETE"
                ),
            }

        # Normalise the result into a consistent structure
        hits      = raw_result.get("hits", [])
        hit_count = len(hits)

        # Severity classification based on hit count and type
        if hit_count == 0:
            severity = "none"
        elif hit_count <= 2 and not any(h.get("type") == "sanctions" for h in hits):
            severity = "low"
        else:
            severity = "high"

        news_result = {
            "hits":      hits,
            "hit_count": hit_count,
            "severity":  severity,
            "sources":   raw_result.get("sources", []),
            "status":    "completed",
        }

    except Exception as e:
        print(f"[Agent 2] Screening failed: {type(e).__name__}")
        news_result = {
            "hits":      [],
            "hit_count": 0,
            "severity":  "unknown",
            "sources":   [],
            "status":    "error",
            "error_code":"SCREENING_EXECUTION_ERROR",
        }

    print(
        f"[Agent 2] Screening status: {news_result['status']} | "
        f"hits: {news_result['hit_count']} | severity: {news_result['severity']}"
    )
    return news_result


# =============================================================================
# SECTION 4 — MAIN AGENT 2 FUNCTION
# =============================================================================

def run_agent2(extracted_data: dict) -> dict:
    """
    Main entry point for Agent 2.

    Steps:
        1. Verify extracted identity fields against the CSV record
        2. Screen the customer against adverse media / blacklists
        3. Bundle both results into verification_result

    Returns:
        verification_result (dict) — ready to be passed to Agent 3
    """

    print(f"\n{'='*60}")
    print("[Agent 2] Starting verification for an authorized KYC subject")
    print(f"{'='*60}")

    # --- Step 1: Identity verification ---
    print("\n[Agent 2] --- Identity verification ---")
    identity_result = verify_identity(extracted_data)

    # --- Step 2: Adverse media screening ---
    print("\n[Agent 2] --- Adverse media screening ---")
    news_result = screen_adverse_media(extracted_data)

    # --- Step 3: Bundle output ---
    verification_result = {
        # From identity check
        "csv_found":       identity_result.get("csv_found"),
        "match_score":     identity_result.get("match_score"),   # 0.0–1.0
        "field_results":   identity_result.get("field_results"),
        "mismatches":      identity_result.get("mismatches"),
        "mrz_note":        identity_result.get("mrz_note"),

        # From news screening
        "news_hits":       news_result.get("hits"),
        "news_hit_count":  news_result.get("hit_count"),
        "news_severity":   news_result.get("severity"),   # "none" | "low" | "high"
        "news_sources":    news_result.get("sources"),
        "screening_status":news_result.get("status", "error"),
        "screening_error": news_result.get("error_code"),

        # Pass-through metadata for Agent 3
        "missing_fields":  extracted_data.get("missing_fields", []),
        "customer_name":   extracted_data.get("full_name"),
        "customer_id":     extracted_data.get("id_number"),
    }

    print(f"\n[Agent 2] Verification complete.")
    print(f"[Agent 2] Match score : {verification_result['match_score']}")
    print(f"[Agent 2] Mismatches  : {verification_result['mismatches']}")
    print(f"[Agent 2] News hits   : {verification_result['news_hit_count']}")
    print(f"[Agent 2] News severity: {verification_result['news_severity']}\n")

    return verification_result


# =============================================================================
# QUICK TEST — run directly to test Agent 2 with mock Agent 1 output
# =============================================================================

if __name__ == "__main__":
    # Simulate extracted_data coming from Agent 1
    mock_extracted_data = {
        "full_name":     "SARAH L. JOHNSON",
        "date_of_birth": "1992-05-25",
        "address":       "567 Oak Lane Springfield CA 90210",
        "gender":        "FEMALE",
        "id_number":     "543210987654",
        "mrz_valid":     True,
        "mrz_id_number": "543210987654",
        "missing_fields":[],
        "csv_record": {
            "full_name":     "SARAH L. JOHNSON",
            "date_of_birth": "1992-05-25",
            "address":       "567 Oak Lane, Springfield, CA 90210",
            "gender":        "FEMALE",
            "id_number":     "543210987654",
        }
    }

    result = run_agent2(mock_extracted_data)

    print("\n--- Agent 2 Output (verification_result) ---")
    for key, value in result.items():
        if key != "field_results":
            print(f"  {key:20s}: {value}")

    print("\n  Field-by-field results:")
    for fr in result.get("field_results", []):
        status = "PASS" if fr["match"] else "FAIL"
        print(f"    [{status}] {fr['field']:15s} score={fr['score']:.2f}  {fr.get('reason') or ''}")
