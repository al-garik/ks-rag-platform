"""Compatibility imports for the S04.1 executable proof."""

from backend.app.model_registry.custody import (
    DOMAIN, MAX_SECRET, CredentialRef, Custody, CustodyError, Envelope, load_key,
)

__all__ = ["DOMAIN", "MAX_SECRET", "CredentialRef", "Custody", "CustodyError", "Envelope", "load_key"]
