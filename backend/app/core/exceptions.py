"""
Shared exceptions for the pipeline.
"""


class LexviaError(Exception):
    """Base exception for Lexvia Operations."""

    def __init__(self, message: str, details: dict | None = None):
        self.message = message
        self.details = details or {}
        super().__init__(message)


class IntakeError(LexviaError):
    """Raised when file ingestion or normalization fails."""


class DuplicateTaskError(LexviaError):
    """Raised when a duplicate task is detected (deduplication)."""


class SchemaDetectionError(LexviaError):
    """Raised when column/schema detection fails."""
