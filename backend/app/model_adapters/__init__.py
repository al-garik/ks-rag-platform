"""S04.1b model operation adapters; deliberately not wired into the application."""

from .adapters import MANIFESTS, AdapterManifest, invoke, require_support, stream_chat
from .wire import AdapterError, ApprovedAttempt, Failure

__all__ = ["MANIFESTS", "AdapterManifest", "AdapterError", "ApprovedAttempt", "Failure",
           "invoke", "require_support", "stream_chat"]
