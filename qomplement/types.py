"""Qomplement SDK response types."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime


@dataclass
class ExtractResult:
    """Result from document extraction."""

    fields: Dict[str, Any]
    """Extracted key-value fields from the document."""

    tables: List[Dict[str, Any]]
    """Tables found in the document."""

    document_type: Optional[str] = None
    """Detected document type (invoice, contract, form, etc.)."""

    language: Optional[str] = None
    """Detected document language (en, es, pt, etc.)."""

    confidence: Optional[int] = None
    """Extraction confidence score (0-100)."""

    pages_processed: int = 0
    """Number of pages processed."""

    processing_time_ms: int = 0
    """Processing time in milliseconds."""

    model: Optional[str] = None
    """OCR model used."""

    detail: Optional[Dict[str, Any]] = None
    """Full AI extraction detail (entities, summary, primary/secondary entities). Only present when detail=True."""

    chunks: Optional[List[Dict[str, Any]]] = None
    """Text chunks if chunk_size was specified."""

    job_id: Optional[str] = None
    """Job ID for reference."""

    raw: Optional[Dict[str, Any]] = None
    """Raw API response."""


@dataclass
class FieldDetail:
    """Detail about a single filled field."""

    field_name: str
    value: Optional[str] = None
    source: Optional[str] = None
    confidence: Optional[float] = None


@dataclass
class FillPDFResult:
    """Result from PDF form filling."""

    file_bytes: bytes
    """The filled PDF file content."""

    fields_filled: int = 0
    """Number of fields that were filled."""

    fields_total: int = 0
    """Total number of fillable fields in the PDF."""

    field_details: List[FieldDetail] = field(default_factory=list)
    """Per-field fill details."""

    job_id: Optional[str] = None
    """Job ID for reference."""

    def save(self, path: str):
        """Save the filled PDF to a file."""
        with open(path, "wb") as f:
            f.write(self.file_bytes)


@dataclass
class FillExcelResult:
    """Result from Excel filling."""

    file_bytes: bytes
    """The filled Excel file content."""

    cells_written: int = 0
    """Number of cells written."""

    sheets_modified: List[str] = field(default_factory=list)
    """List of sheet names that were modified."""

    job_id: Optional[str] = None
    """Job ID for reference."""

    def save(self, path: str):
        """Save the filled Excel to a file."""
        with open(path, "wb") as f:
            f.write(self.file_bytes)


@dataclass
class Job:
    """A processing job."""

    id: str
    type: str
    status: str
    progress: Optional[Dict[str, Any]] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    processing_time_ms: Optional[int] = None


@dataclass
class UsageInfo:
    """API usage statistics."""

    period: str
    requests: int = 0
    pages_processed: int = 0
    ocr_tokens: int = 0
    structuring_tokens: int = 0
    pdfs_filled: int = 0
    excels_filled: int = 0
    daily_breakdown: List[Dict[str, Any]] = field(default_factory=list)
