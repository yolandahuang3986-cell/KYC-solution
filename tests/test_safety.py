import unittest
from unittest.mock import patch

from agent2_verification import screen_adverse_media
from agent3_risk_scoring import run_agent3


class ScreeningSafetyTests(unittest.TestCase):
    def setUp(self):
        self.subject = {
            "full_name": "SYNTHETIC PERSON",
            "date_of_birth": "1990-01-01",
            "id_number": "SYNTHETIC-001",
        }

    def test_unconfigured_screening_is_not_reported_as_clear(self):
        result = screen_adverse_media(self.subject)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["severity"], "unknown")

    def test_screening_exception_is_not_reported_as_clear(self):
        with patch("agent2_verification.AdverseMedia.search", side_effect=RuntimeError("boom")):
            result = screen_adverse_media(self.subject)
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error_code"], "SCREENING_EXECUTION_ERROR")

    def test_incomplete_screening_forces_manual_review(self):
        result = run_agent3(
            {
                "customer_name": "SYNTHETIC PERSON",
                "customer_id": "SYNTHETIC-001",
                "csv_found": True,
                "match_score": 1.0,
                "mismatches": [],
                "mrz_note": None,
                "news_severity": "unknown",
                "news_hit_count": 0,
                "news_hits": [],
                "screening_status": "error",
                "missing_fields": [],
            }
        )
        self.assertEqual(result["decision"], "REVIEW")


if __name__ == "__main__":
    unittest.main()
