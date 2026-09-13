"""Explicit placeholder for a customer-authorized screening provider.

The legacy project previously returned an empty hit list, which made an
unconfigured provider indistinguishable from a completed clear screening.
This module now reports that screening is not configured so callers can fail
closed to human review.
"""


def search(*, name=None, dob=None, id_number=None):
    del name, dob, id_number
    return {
        "status": "not_configured",
        "hits": [],
        "sources": [],
        "error_code": "SCREENING_PROVIDER_NOT_CONFIGURED",
    }


def check_adverse_media(name):
    return search(name=name)
