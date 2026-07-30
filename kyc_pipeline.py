"""
=============================================================================
KYC PIPELINE — MAIN RUNNER
=============================================================================
Purpose : Wires Agent 1 → Agent 2 → Agent 3 together into a single pipeline.
          Can process one customer at a time, or a full batch from a folder.

Usage:
    # Single customer
    python kyc_pipeline.py --image sample_id_card.png --csv customers.csv

    # Batch (folder of images)
    python kyc_pipeline.py --batch ./id_images/ --csv customers.csv

    # Run built-in demo (no files needed)
    python kyc_pipeline.py --demo

How agents are connected:
    extracted_data     = run_agent1(image_path, csv_path)
    verification_result= run_agent2(extracted_data)
    risk_result        = run_agent3(verification_result)

    Each agent's output dict is the next agent's only input.
    No globals. No shared state.
=============================================================================
"""

import os
import json
import argparse
from datetime import datetime

# Import the three agents
from agent1_extraction    import run_agent1
from agent2_verification  import run_agent2
from agent3_risk_scoring  import run_agent3


# =============================================================================
# SECTION 1 — SINGLE CUSTOMER PIPELINE
# =============================================================================

def run_pipeline(image_path: str, csv_path: str) -> dict:
    """
    Run the full KYC pipeline for a single customer ID card image.

    The three agents are chained by passing each agent's output dict
    directly as the next agent's argument — that is the entire
    'connection' between agents.

    Returns:
        risk_result (dict) — the final output of the pipeline
    """

    print(f"\n{'#'*62}")
    print(f"# KYC PIPELINE STARTED")
    print(f"# Image : {image_path}")
    print(f"# CSV   : {csv_path}")
    print(f"# Time  : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'#'*62}")

    # ------------------------------------------------------------------
    # STEP 1 — Agent 1: Extract identity fields from the ID card image
    #          and read the matching row from the daily CSV.
    #
    #   Inputs : image_path (str), csv_path (str)
    #   Output : extracted_data (dict)
    #            {full_name, date_of_birth, address, gender, id_number,
    #             mrz_valid, csv_record, missing_fields, ...}
    # ------------------------------------------------------------------
    extracted_data = run_agent1(image_path, csv_path)

    # Safety check: if Agent 1 completely failed, abort early
    if not extracted_data:
        print("[Pipeline] ERROR: Agent 1 returned no data. Aborting.")
        return {"decision": "REJECT", "final_score": 100, "error": "Agent 1 extraction failed"}

    # ------------------------------------------------------------------
    # STEP 2 — Agent 2: Verify extracted fields against the CSV record,
    #          and screen the customer against adverse media.
    #
    #   Input  : extracted_data (dict)  ← Agent 1's output
    #   Output : verification_result (dict)
    #            {match_score, mismatches, news_hits, news_severity, ...}
    # ------------------------------------------------------------------
    verification_result = run_agent2(extracted_data)

    # ------------------------------------------------------------------
    # STEP 3 — Agent 3: Compute weighted risk score and make decision.
    #
    #   Input  : verification_result (dict)  ← Agent 2's output
    #   Output : risk_result (dict)
    #            {final_score, decision, components, audit_report, ...}
    # ------------------------------------------------------------------
    risk_result = run_agent3(verification_result)

    print(f"\n{'#'*62}")
    print(f"# PIPELINE COMPLETE")
    print(f"# Customer : {risk_result.get('customer_name')}")
    print(f"# Score    : {risk_result.get('final_score')}/100")
    print(f"# Decision : {risk_result.get('decision')}")
    print(f"{'#'*62}\n")

    return risk_result


# =============================================================================
# SECTION 2 — BATCH PROCESSING
# =============================================================================

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff"}

def run_batch(image_folder: str, csv_path: str, output_dir: str = "kyc_results") -> list:
    """
    Process every ID card image in a folder through the full pipeline.

    Results are saved as:
        kyc_results/
            summary.json          ← all decisions in one file
            SARAH_L_JOHNSON.json  ← individual report per customer

    Returns:
        results (list of risk_result dicts)
    """

    # Collect all image files from the folder
    image_files = [
        os.path.join(image_folder, f)
        for f in sorted(os.listdir(image_folder))
        if os.path.splitext(f)[1].lower() in SUPPORTED_EXTENSIONS
    ]

    if not image_files:
        print(f"[Pipeline] No image files found in {image_folder}")
        return []

    print(f"\n[Pipeline] Found {len(image_files)} image(s) to process.")

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    results     = []
    pass_count  = 0
    review_count= 0
    reject_count= 0

    for i, image_path in enumerate(image_files, 1):
        print(f"\n[Pipeline] Processing {i}/{len(image_files)}: {os.path.basename(image_path)}")

        try:
            result = run_pipeline(image_path, csv_path)
        except Exception as e:
            print(f"[Pipeline] ERROR processing {image_path}: {e}")
            result = {
                "image_path": image_path,
                "decision":   "REVIEW",    # flag for analyst when pipeline errors
                "final_score": 50,
                "error":       str(e),
            }

        result["image_path"] = image_path
        results.append(result)

        # Tally decisions
        decision = result.get("decision", "REVIEW")
        if decision == "PASS":    pass_count   += 1
        elif decision == "REVIEW":review_count += 1
        elif decision == "REJECT":reject_count += 1

        # Save individual JSON report
        safe_name = (result.get("customer_name") or os.path.basename(image_path))
        safe_name = safe_name.replace(" ", "_").replace(".", "")
        report_path = os.path.join(output_dir, f"{safe_name}.json")
        save_result(result, report_path)

    # Save batch summary
    summary = {
        "run_timestamp":  datetime.now().isoformat(),
        "total_processed":len(results),
        "pass":           pass_count,
        "review":         review_count,
        "reject":         reject_count,
        "results": [
            {
                "customer":  r.get("customer_name"),
                "id":        r.get("customer_id"),
                "score":     r.get("final_score"),
                "decision":  r.get("decision"),
            }
            for r in results
        ]
    }
    summary_path = os.path.join(output_dir, "summary.json")
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    # Print batch summary table
    print(f"\n{'='*62}")
    print(f"  BATCH SUMMARY — {len(results)} customers processed")
    print(f"{'='*62}")
    print(f"  {'Customer':<25} {'Score':>6}  {'Decision'}")
    print(f"  {'-'*50}")
    for r in results:
        name     = (r.get("customer_name") or "UNKNOWN")[:24]
        score    = r.get("final_score", "—")
        decision = r.get("decision", "—")
        marker   = {"PASS": "✓", "REVIEW": "⚠", "REJECT": "✗"}.get(decision, " ")
        print(f"  {name:<25} {score:>6.1f}  {marker} {decision}")
    print(f"{'='*62}")
    print(f"  PASS: {pass_count}  |  REVIEW: {review_count}  |  REJECT: {reject_count}")
    print(f"  Full results saved to: {output_dir}/")
    print(f"{'='*62}\n")

    return results


# =============================================================================
# SECTION 3 — OUTPUT HELPERS
# =============================================================================

def save_result(risk_result: dict, path: str):
    """
    Save a single risk_result dict to a JSON file.
    Skips the audit_report string (already printed to console)
    and the components list for brevity — add them back if needed.
    """
    saveable = {
        k: v for k, v in risk_result.items()
        if k not in ("components",)   # components are verbose; keep audit_report
    }
    with open(path, "w") as f:
        json.dump(saveable, f, indent=2, default=str)
    print(f"[Pipeline] Report saved: {path}")


# =============================================================================
# SECTION 4 — DEMO MODE (no real files needed)
# =============================================================================

def run_demo():
    """
    Run the pipeline with fully mocked data — no image or CSV needed.
    Useful for testing Agent 2 and Agent 3 logic without OCR dependencies.

    Demonstrates all three decision outcomes using the three sample customers
    from the uploaded ID card image.
    """

    print("\n" + "="*62)
    print("  KYC PIPELINE — DEMO MODE")
    print("  (Using mock data — no real files required)")
    print("="*62)

    # Mock extracted_data as if Agent 1 already ran
    demo_customers = [
        {
            "label": "Sarah L. Johnson — expected: PASS",
            "extracted_data": {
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
                },
            },
        },
        {
            "label": "Michael K. Wong — expected: REJECT",
            "extracted_data": {
                "full_name":     "MICHAEL K. WONG",
                "date_of_birth": "1985-03-07",   # mismatched from CSV
                "address":       "99 Fake Street Seattle WA",
                "gender":        "MALE",
                "id_number":     "210987654321",
                "mrz_valid":     False,            # tamper signal
                "mrz_id_number": "210987654321",
                "missing_fields":[],
                "csv_record": {
                    "full_name":     "MICHAEL K. WONG",
                    "date_of_birth": "1980-03-07",
                    "address":       "98 Maple Ave, Seattle, WA 98101",
                    "gender":        "MALE",
                    "id_number":     "210987654321",
                },
            },
        },
        {
            "label": "David R. Garcia — expected: REVIEW",
            "extracted_data": {
                "full_name":     "DAVID R. GARCIA",
                "date_of_birth": "1987-12-15",
                "address":       "432 Willow Street Miami FL",   # minor OCR diff
                "gender":        "MALE",
                "id_number":     "678521094321",
                "mrz_valid":     True,
                "mrz_id_number": "678521094321",
                "missing_fields":[],
                "csv_record": {
                    "full_name":     "DAVID R. GARCIA",
                    "date_of_birth": "1987-12-15",
                    "address":       "432 Willow St, Miami, FL 33130",
                    "gender":        "MALE",
                    "id_number":     "678521094321",
                },
            },
        },
    ]

    # Mock news screening results (simulating AdverseMedia.py responses)
    demo_news = [
        # Sarah — clean
        {
            "news_severity":  "none",
            "news_hit_count": 0,
            "news_hits":      [],
            "news_sources":   ["OFAC", "WorldCheck"],
        },
        # Michael — high risk
        {
            "news_severity":  "high",
            "news_hit_count": 3,
            "news_hits": [
                {"type": "sanctions", "source": "OFAC",       "description": "Sanctions match"},
                {"type": "news",      "source": "Reuters",    "description": "Fraud investigation"},
                {"type": "pep",       "source": "WorldCheck", "description": "Politically exposed person"},
            ],
            "news_sources": ["OFAC", "WorldCheck", "Reuters"],
        },
        # David — low risk
        {
            "news_severity":  "low",
            "news_hit_count": 1,
            "news_hits": [
                {"type": "news", "source": "LocalNews", "description": "Minor civil dispute"}
            ],
            "news_sources": ["OFAC", "WorldCheck"],
        },
    ]

    all_results = []

    for customer, news in zip(demo_customers, demo_news):
        print(f"\n{'—'*62}")
        print(f"  {customer['label']}")
        print(f"{'—'*62}")

        # Simulate Agent 2 output by merging identity check + mock news
        from agent2_verification import verify_identity
        identity_result = verify_identity(customer["extracted_data"])

        verification_result = {
            **identity_result,
            **news,
            "missing_fields": customer["extracted_data"].get("missing_fields", []),
            "customer_name":  customer["extracted_data"].get("full_name"),
            "customer_id":    customer["extracted_data"].get("id_number"),
        }

        # Run Agent 3 on the combined result
        risk_result = run_agent3(verification_result)
        all_results.append(risk_result)

    # Final summary
    print(f"\n{'='*62}")
    print("  DEMO COMPLETE — FINAL DECISIONS")
    print(f"{'='*62}")
    markers = {"PASS": "✓", "REVIEW": "⚠", "REJECT": "✗"}
    for r in all_results:
        m = markers.get(r["decision"], " ")
        print(f"  {m} {r['customer_name']:<25} score={r['final_score']:5.1f}  {r['decision']}")
    print(f"{'='*62}\n")


# =============================================================================
# SECTION 5 — COMMAND LINE INTERFACE
# =============================================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="KYC Pipeline — Customer Identity Assurance"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--image",  help="Path to a single ID card image")
    group.add_argument("--batch",  help="Path to folder of ID card images")
    group.add_argument("--demo",   action="store_true", help="Run demo with mock data")

    parser.add_argument("--csv",    help="Path to daily CSV file (required unless --demo)")
    parser.add_argument("--output", default="kyc_results", help="Output folder for results")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.demo:
        run_demo()

    elif args.image:
        if not args.csv:
            print("ERROR: --csv is required when using --image")
        else:
            result = run_pipeline(args.image, args.csv)
            save_result(result, os.path.join(args.output, "result.json"))

    elif args.batch:
        if not args.csv:
            print("ERROR: --csv is required when using --batch")
        else:
            run_batch(args.batch, args.csv, args.output)
