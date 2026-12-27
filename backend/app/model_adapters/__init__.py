"""Managed provider dialect metadata and bounded failure codes."""

from .adapters import MANIFESTS, AdapterManifest
from .wire import AdapterError, Failure

__all__ = ["MANIFESTS", "AdapterManifest", "AdapterError", "Failure"]
