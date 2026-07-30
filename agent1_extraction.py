from __future__ import annotations
"""
=============================================================================
KYC PIPELINE — AGENT 1: CUSTOMER IDENTIFICATION & EXTRACTION
=============================================================================
Role    : Action Agent
Purpose : Extract structured identity fields from an ID card image (via OCR)
          and read the corresponding record from the daily CSV file.
          Does NOT compare or score — it only reads, normalises, and flags gaps.

Output  : extracted_data (dict) passed to Agent 2

Dependencies:
    pip install pytesseract pillow mrz pandas layoutparser
    Also requires Tesseract OCR installed on your system:
        - Windows : https://github.com/UB-Mannheim/tesseract/wiki
        - Mac     : brew install tesseract
        - Linux   : sudo apt install tesseract-ocr
=============================================================================
"""

import re
import pandas as pd
from datetime import datetime
from PIL import Image
import pytesseract

# Optional: use LayoutParser for better region detection on structured cards.
# Falls back gracefully to full-image pytesseract if not installed.
try:
    import layoutparser as lp
    LAYOUTPARSER_AVAILABLE = True
except ImportError:
    LAYOUTPARSER_AVAILABLE = False

# Optional: use the `mrz` library to decode the machine-readable zone.
try:
    from mrz.checker.td1 import TD1CodeChecker   # TD1 = 3-line MRZ (ID cards)
    from mrz.checker.td3 import TD3CodeChecker   # TD3 = 2-line MRZ (passports)
    MRZ_AVAILABLE = True
except ImportError:
    MRZ_AVAILABLE = False


# =============================================================================
# SECTION 1 — OCR HELPERS
# =============================================================================

def run_ocr(image_path: str) -> str:
    """
    Run pytesseract on the full ID card image and return raw text.
    Uses a Tesseract config tuned for printed, structured card text.
    """
    image = Image.open(image_path)

    # PSM 6 = assume a single uniform block of text (good for ID cards)
    custom_config = r"--oem 3 --psm 6"
    raw_text = pytesseract.image_to_string(image, config=custom_config)
    return raw_text


def extract_field(pattern: str, text: str, group: int = 1) -> str | None:
    """
    Helper: search for a regex pattern in OCR text.
    Returns the matched group, or None if not found.
    """
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        return match.group(group).strip()
    return None


# =============================================================================
# SECTION 2 — FIELD EXTRACTION FROM OCR TEXT
# =============================================================================

def parse_ocr_fields(raw_text: str) -> dict:
    """
    Extract each identity field from the raw OCR text using regex patterns
    matched to the card format seen in the sample images.

    Patterns are written to be tolerant of minor OCR noise (extra spaces,
    slight character misreads like 0/O or 1/I).
    """

    fields = {}

    # --- Full name ---
    # Card format: "Name:  SARAH L. JOHNSON"
    fields["full_name"] = extract_field(
        r"Name[:\s]+([A-Z][A-Z\s.'-]+)", raw_text
    )

    # --- Date of birth ---
    # Card format: "Date of Birth:  25 May 1992"
    dob_raw = extract_field(
        r"Date of Birth[:\s]+(\d{1,2}\s+\w+\s+\d{4})", raw_text
    )
    fields["date_of_birth"] = normalise_date(dob_raw)   # → "1992-05-25"

    # --- Address ---
    # Multi-line: "Address:  567 Oak Lane\n  Springfield, CA 90210"
    # Strategy: grab everything between "Address:" and the next labelled field
    address_match = re.search(
        r"Address[:\s]+([\s\S]+?)(?=Date of Birth|Gender|ID Number)",
        raw_text, re.IGNORECASE
    )
    if address_match:
        # Collapse newlines and extra whitespace into a single string
        fields["address"] = " ".join(address_match.group(1).split())
    else:
        fields["address"] = None

    # --- Gender ---
    # Card format: "Gender:  FEMALE"
    fields["gender"] = extract_field(
        r"Gender[:\s]+(MALE|FEMALE)", raw_text
    )

    # --- ID number ---
    # Card format: "ID Number:  5432 1098 7654"
    id_raw = extract_field(
        r"ID Number[:\s]+([\d\s]{10,20})", raw_text
    )
    # Normalise: strip spaces so "5432 1098 7654" → "543210987654"
    fields["id_number"] = id_raw.replace(" ", "") if id_raw else None

    return fields


def normalise_date(date_str: str | None) -> str | None:
    """
    Convert a date string in various formats to ISO 8601 (YYYY-MM-DD).
    Handles: "25 May 1992", "07 Mar 1980", "15 Dec 1987"
    """
    if not date_str:
        return None
    formats = ["%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%d/%m/%Y"]
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return date_str   # Return as-is if no format matched (flag as uncertain)


# =============================================================================
# SECTION 3 — MRZ DECODING (cross-check layer)
# =============================================================================

def parse_mrz(raw_text: str) -> dict:
    """
    Find and decode the MRZ lines from the OCR text.

    MRZ lines look like:
        IDUSA<JOHNSON<SARAH<L<<<<<<<
        543210987654F9205253F8<<<<8

    The `mrz` library validates check digits and returns structured fields.
    Falls back to a basic regex parse if the library is unavailable.
    """
    mrz_data = {
        "mrz_surname": None,
        "mrz_given_names": None,
        "mrz_id_number": None,
        "mrz_dob": None,
        "mrz_sex": None,
        "mrz_nationality": None,
        "mrz_expiry": None,
        "mrz_valid": False,
    }

    # Extract MRZ lines — they contain only uppercase letters, digits, and <
    mrz_lines = re.findall(r"[A-Z0-9<]{20,}", raw_text)

    if len(mrz_lines) < 2:
        return mrz_data   # Could not find MRZ lines

    line1, line2 = mrz_lines[0], mrz_lines[1]

    if MRZ_AVAILABLE:
        # --- Use mrz library for validated parsing ---
        try:
            checker = TD1CodeChecker(line1 + "\n" + line2 + "\n")
            fields = checker.fields()
            mrz_data.update({
                "mrz_surname":      fields.surname,
                "mrz_given_names":  fields.name,
                "mrz_id_number":    fields.document_number,
                "mrz_dob":          fields.birth_date,
                "mrz_sex":          fields.sex,
                "mrz_nationality":  fields.nationality,
                "mrz_expiry":       fields.expiry_date,
                "mrz_valid":        checker.valid(),
            })
        except Exception:
            pass   # Fall through to regex fallback

    else:
        # --- Regex fallback (no library) ---
        # Line 1: "IDUSA<JOHNSON<SARAH<L<<<<<<"
        #          ^^  ^ ← country + name
        name_part = line1[5:].replace("<", " ").strip()
        name_parts = name_part.split("  ")   # Double space separates surname from given
        mrz_data["mrz_surname"]     = name_parts[0].strip() if len(name_parts) > 0 else None
        mrz_data["mrz_given_names"] = name_parts[1].strip() if len(name_parts) > 1 else None
        mrz_data["mrz_nationality"] = line1[2:5]

        # Line 2: first 9 chars = document number
        mrz_data["mrz_id_number"] = line2[:9].replace("<", "")
        # Chars 13-18 = date of birth YYMMDD
        dob_raw = line2[13:19]
        mrz_data["mrz_dob"] = f"19{dob_raw[:2]}-{dob_raw[2:4]}-{dob_raw[4:6]}"
        # Char 20 = sex
        mrz_data["mrz_sex"] = line2[20] if len(line2) > 20 else None

    return mrz_data


# =============================================================================
# SECTION 4 — CSV LOOKUP
# =============================================================================

def lookup_csv_record(csv_path: str, id_number: str) -> dict | None:
    """
    Load the daily CSV and find the row matching the given ID number.
    Returns a dict of the CSV fields, or None if no match is found.

    Expected CSV columns (adjust to match your actual file):
        id_number, full_name, date_of_birth, address, gender
    """
    try:
        df = pd.read_csv(csv_path, dtype=str)
    except FileNotFoundError:
        print(f"[Agent 1] ERROR: CSV file not found at {csv_path}")
        return None

    # Normalise CSV id_number column: strip spaces for matching
    df["id_number_clean"] = df["id_number"].str.replace(r"\s+", "", regex=True)

    match = df[df["id_number_clean"] == id_number]

    if match.empty:
        print(f"[Agent 1] WARNING: No CSV record found for ID {id_number}")
        return None

    row = match.iloc[0].to_dict()

    # Normalise the date in the CSV to ISO format too
    row["date_of_birth"] = normalise_date(row.get("date_of_birth"))

    return row


# =============================================================================
# SECTION 5 — COMPLETENESS CHECK
# =============================================================================

def check_completeness(ocr_fields: dict) -> list:
    """
    Identify which core fields could not be extracted from the ID card.
    Returns a list of missing field names.
    This list is forwarded to Agent 3 as a completeness penalty.
    """
    required_fields = ["full_name", "date_of_birth", "address", "gender", "id_number"]
    missing = [f for f in required_fields if not ocr_fields.get(f)]
    return missing


# =============================================================================
# SECTION 6 — MAIN AGENT 1 FUNCTION
# =============================================================================

def run_agent1(image_path: str, csv_path: str) -> dict:
    """
    Main entry point for Agent 1.

    Steps:
        1. Run OCR on the ID card image
        2. Parse identity fields from OCR text
        3. Decode the MRZ for cross-validation
        4. Look up the matching row in the daily CSV
        5. Bundle everything into extracted_data and return

    Returns:
        extracted_data (dict) — ready to be passed to Agent 2
    """

    print(f"\n{'='*60}")
    print(f"[Agent 1] Starting extraction for: {image_path}")
    print(f"{'='*60}")

    # --- Step 1: OCR ---
    print("[Agent 1] Running OCR...")
    raw_text = run_ocr(image_path)
    print(f"[Agent 1] Raw OCR output:\n{raw_text}\n")

    # --- Step 2: Parse fields from OCR ---
    print("[Agent 1] Parsing identity fields...")
    ocr_fields = parse_ocr_fields(raw_text)
    print(f"[Agent 1] OCR fields: {ocr_fields}")

    # --- Step 3: Decode MRZ ---
    print("[Agent 1] Decoding MRZ...")
    mrz_fields = parse_mrz(raw_text)
    print(f"[Agent 1] MRZ fields: {mrz_fields}")

    # --- Step 4: CSV lookup ---
    id_number = ocr_fields.get("id_number")
    csv_record = None
    if id_number:
        print(f"[Agent 1] Looking up CSV for ID: {id_number}...")
        csv_record = lookup_csv_record(csv_path, id_number)
    else:
        print("[Agent 1] WARNING: Could not extract ID number — skipping CSV lookup.")

    # --- Step 5: Completeness check ---
    missing_fields = check_completeness(ocr_fields)
    if missing_fields:
        print(f"[Agent 1] WARNING: Missing fields: {missing_fields}")

    # --- Step 6: Bundle output ---
    extracted_data = {
        # Core identity fields from OCR
        "full_name":        ocr_fields.get("full_name"),
        "date_of_birth":    ocr_fields.get("date_of_birth"),
        "address":          ocr_fields.get("address"),
        "gender":           ocr_fields.get("gender"),
        "id_number":        ocr_fields.get("id_number"),

        # MRZ cross-check fields
        "mrz_valid":        mrz_fields.get("mrz_valid", False),
        "mrz_id_number":    mrz_fields.get("mrz_id_number"),
        "mrz_dob":          mrz_fields.get("mrz_dob"),
        "mrz_nationality":  mrz_fields.get("mrz_nationality"),
        "mrz_expiry":       mrz_fields.get("mrz_expiry"),

        # CSV ground truth record (full row, unmodified)
        "csv_record":       csv_record,

        # Quality metadata for Agent 3
        "missing_fields":   missing_fields,
        "image_path":       image_path,
    }

    print(f"\n[Agent 1] Extraction complete.")
    print(f"[Agent 1] extracted_data keys: {list(extracted_data.keys())}")
    print(f"[Agent 1] Missing fields: {missing_fields}")
    print(f"[Agent 1] MRZ valid: {mrz_fields.get('mrz_valid')}\n")

    return extracted_data


# =============================================================================
# QUICK TEST — run this file directly to test on a single image
# =============================================================================

if __name__ == "__main__":
    # Replace these paths with your actual files
    TEST_IMAGE = "sample_id_card.png"
    TEST_CSV   = "customers.csv"

    result = run_agent1(TEST_IMAGE, TEST_CSV)

    print("\n--- Agent 1 Output (extracted_data) ---")
    for key, value in result.items():
        print(f"  {key:20s}: {value}")
