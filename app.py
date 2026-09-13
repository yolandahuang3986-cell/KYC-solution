"""
=============================================================================
KYC PIPELINE — FLASK WEB SERVER
=============================================================================
Purpose : Exposes the KYC pipeline as a simple REST API so the demo UI
          can upload an ID card image and receive a live risk result.

Endpoints:
    POST /api/run        — upload image, run full pipeline, return result
    POST /api/demo       — run pipeline with mock data (no image needed)
    GET  /               — serve the demo UI (index.html)

Run:
    pip install flask flask-cors
    python app.py

Then open: http://localhost:5000
=============================================================================
"""

import os
import secrets
import uuid
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Import the three agents and pipeline runner
from agent1_extraction   import run_agent1
from agent2_verification import run_agent2, verify_identity
from agent3_risk_scoring import run_agent3

app = Flask(__name__, static_url_path='', static_folder='.')
app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("KYC_MAX_UPLOAD_BYTES", "10485760"))

allowed_origins = [
    value.strip()
    for value in os.getenv("KYC_ALLOWED_ORIGINS", "").split(",")
    if value.strip()
]
if allowed_origins:
    CORS(app, resources={r"/api/*": {"origins": allowed_origins}})

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

CSV_PATH = "customers.csv"   # Update this to your actual CSV path
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff"}


def _authorized_for_real_data() -> bool:
    expected = os.getenv("KYC_API_TOKEN")
    supplied = request.headers.get("Authorization", "")
    if not expected or not supplied.startswith("Bearer "):
        return False
    return secrets.compare_digest(supplied.removeprefix("Bearer "), expected)


def _temporary_path(filename: str, *, fallback_suffix: str) -> str:
    safe_name = secure_filename(filename)
    suffix = os.path.splitext(safe_name)[1].lower() or fallback_suffix
    return os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4().hex}{suffix}")


# =============================================================================
# ROUTE: Serve the demo UI
# =============================================================================

@app.route("/")
def index():
    return send_from_directory(".", "index.html")


# =============================================================================
# ROUTE: Run real pipeline with uploaded image
# =============================================================================

@app.route("/api/run", methods=["POST"])
def run_real():
    """
    Accepts a multipart form upload with an ID card image.
    Runs the full Agent 1 → 2 → 3 pipeline and returns the result as JSON.

    Form fields:
        image  (file)   — the ID card image
        csv    (file)   — optional daily CSV (uses default if not provided)
    """
    if not _authorized_for_real_data():
        return jsonify({"error": "Authorized real-data session required"}), 401

    if "image" not in request.files:
        return jsonify({"error": "No image file uploaded"}), 400

    image_file = request.files["image"]
    if image_file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    image_suffix = os.path.splitext(secure_filename(image_file.filename))[1].lower()
    if image_suffix not in ALLOWED_IMAGE_EXTENSIONS:
        return jsonify({"error": "Unsupported image type"}), 400

    temporary_paths = []
    image_path = _temporary_path(image_file.filename, fallback_suffix=".img")
    image_file.save(image_path)
    temporary_paths.append(image_path)

    # Use uploaded CSV if provided, otherwise fall back to default
    csv_path = CSV_PATH
    if "csv" in request.files and request.files["csv"].filename:
        csv_file = request.files["csv"]
        csv_path = _temporary_path(csv_file.filename, fallback_suffix=".csv")
        csv_file.save(csv_path)
        temporary_paths.append(csv_path)

    try:
        # --- Run the pipeline ---
        extracted_data      = run_agent1(image_path, csv_path)
        verification_result = run_agent2(extracted_data)
        risk_result         = run_agent3(verification_result)

        # Attach intermediate results so the UI can show each stage
        response = build_response(extracted_data, verification_result, risk_result)
        return jsonify(response)

    except Exception as e:
        incident_id = uuid.uuid4().hex
        print(f"[KYC API] Run {incident_id} failed with {type(e).__name__}")
        return jsonify({"error": "KYC execution failed", "incident_id": incident_id}), 500

    finally:
        for temporary_path in temporary_paths:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)


# =============================================================================
# ROUTE: Demo mode — mock data, no real image needed
# =============================================================================

DEMO_CUSTOMERS = {
    "sarah": {
        "extracted_data": {
            "full_name": "SARAH L. JOHNSON", "date_of_birth": "1992-05-25",
            "address": "567 Oak Lane Springfield CA 90210", "gender": "FEMALE",
            "id_number": "543210987654", "mrz_valid": True,
            "mrz_id_number": "543210987654", "missing_fields": [],
            "csv_record": {
                "full_name": "SARAH L. JOHNSON", "date_of_birth": "1992-05-25",
                "address": "567 Oak Lane, Springfield, CA 90210",
                "gender": "FEMALE", "id_number": "543210987654",
            },
        },
        "news": {"news_severity": "none", "news_hit_count": 0, "news_hits": [], "news_sources": ["OFAC", "WorldCheck"]},
    },
    "michael": {
        "extracted_data": {
            "full_name": "MICHAEL K. WONG", "date_of_birth": "1985-03-07",
            "address": "99 Fake Street Seattle WA", "gender": "MALE",
            "id_number": "210987654321", "mrz_valid": False,
            "mrz_id_number": "210987654321", "missing_fields": [],
            "csv_record": {
                "full_name": "MICHAEL K. WONG", "date_of_birth": "1980-03-07",
                "address": "98 Maple Ave, Seattle, WA 98101",
                "gender": "MALE", "id_number": "210987654321",
            },
        },
        "news": {
            "news_severity": "high", "news_hit_count": 3,
            "news_hits": [
                {"type": "sanctions", "source": "OFAC",       "description": "Sanctions list match"},
                {"type": "news",      "source": "Reuters",    "description": "Fraud investigation 2024"},
                {"type": "pep",       "source": "WorldCheck", "description": "Politically exposed person"},
            ],
            "news_sources": ["OFAC", "WorldCheck", "Reuters"],
        },
    },
    "david": {
        "extracted_data": {
            "full_name": "DAVID R. GARCIA", "date_of_birth": "1987-12-15",
            "address": "432 Willow Street Miami FL", "gender": "MALE",
            "id_number": "678521094321", "mrz_valid": True,
            "mrz_id_number": "678521094321", "missing_fields": [],
            "csv_record": {
                "full_name": "DAVID R. GARCIA", "date_of_birth": "1987-12-15",
                "address": "432 Willow St, Miami, FL 33130",
                "gender": "MALE", "id_number": "678521094321",
            },
        },
        "news": {
            "news_severity": "low", "news_hit_count": 1,
            "news_hits": [{"type": "news", "source": "LocalNews", "description": "Minor civil dispute 2023"}],
            "news_sources": ["OFAC", "WorldCheck"],
        },
    },
}


@app.route("/api/demo", methods=["POST"])
def run_demo():
    """
    Run the pipeline with pre-loaded mock data for one of the three
    sample customers. No image upload required.

    JSON body: { "customer": "sarah" | "michael" | "david" }
    """
    body    = request.get_json() or {}
    key     = body.get("customer", "sarah").lower()
    profile = DEMO_CUSTOMERS.get(key, DEMO_CUSTOMERS["sarah"])

    extracted_data = profile["extracted_data"]
    news           = profile["news"]

    try:
        identity_result = verify_identity(extracted_data)
        verification_result = {
            **identity_result,
            **news,
            "screening_status": news.get("screening_status", "completed"),
            "missing_fields": extracted_data.get("missing_fields", []),
            "customer_name":  extracted_data.get("full_name"),
            "customer_id":    extracted_data.get("id_number"),
        }
        risk_result = run_agent3(verification_result)
        response    = build_response(extracted_data, verification_result, risk_result)
        return jsonify(response)

    except Exception as e:
        incident_id = uuid.uuid4().hex
        print(f"[KYC API] Synthetic run {incident_id} failed with {type(e).__name__}")
        return jsonify({"error": "Synthetic KYC execution failed", "incident_id": incident_id}), 500


# =============================================================================
# HELPER — Build a clean JSON response for the UI
# =============================================================================

def build_response(extracted_data, verification_result, risk_result):
    """
    Combine all three agents' outputs into one structured JSON response
    that the UI can render stage by stage.
    """
    return {
        "agent1": {
            "full_name":      extracted_data.get("full_name"),
            "date_of_birth":  extracted_data.get("date_of_birth"),
            "address":        extracted_data.get("address"),
            "gender":         extracted_data.get("gender"),
            "id_number":      extracted_data.get("id_number"),
            "mrz_valid":      extracted_data.get("mrz_valid"),
            "missing_fields": extracted_data.get("missing_fields", []),
        },
        "agent2": {
            "csv_found":      verification_result.get("csv_found"),
            "match_score":    verification_result.get("match_score"),
            "mismatches":     verification_result.get("mismatches", []),
            "mrz_note":       verification_result.get("mrz_note"),
            "news_severity":  verification_result.get("news_severity"),
            "news_hit_count": verification_result.get("news_hit_count"),
            "news_hits":      verification_result.get("news_hits", []),
            "field_results":  verification_result.get("field_results", []),
        },
        "agent3": {
            "final_score": risk_result.get("final_score"),
            "decision":    risk_result.get("decision"),
            "components":  risk_result.get("components", []),
            "audit_report":risk_result.get("audit_report"),
            "timestamp":   risk_result.get("timestamp"),
        },
    }


# =============================================================================
# START SERVER
# =============================================================================

if __name__ == "__main__":
    print("\n" + "="*50)
    print("  KYC Demo Server starting...")
    print("  Open: http://localhost:5000")
    print("="*50 + "\n")
    app.run(
        debug=os.getenv("KYC_DEBUG", "false").lower() == "true",
        host=os.getenv("KYC_HOST", "127.0.0.1"),
        port=int(os.getenv("KYC_PORT", "5000")),
    )
