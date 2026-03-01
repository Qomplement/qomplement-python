"""
qomplement — Python SDK for the Qomplement StructDatafy API.

Extract structured data from documents and fill PDF/Excel forms with AI.

Usage:
    from qomplement import Qomplement

    client = Qomplement("sd_your_api_key")
    result = client.extract("document.pdf")
    print(result.fields)
"""

from qomplement.client import Qomplement
from qomplement.types import (
    ExtractResult,
    FillPDFResult,
    FillExcelResult,
    Job,
    UsageInfo,
)
from qomplement.exceptions import (
    QomplementError,
    AuthenticationError,
    RateLimitError,
    NotFoundError,
    ValidationError,
)

__version__ = "0.1.0"
__all__ = [
    "Qomplement",
    "ExtractResult",
    "FillPDFResult",
    "FillExcelResult",
    "Job",
    "UsageInfo",
    "QomplementError",
    "AuthenticationError",
    "RateLimitError",
    "NotFoundError",
    "ValidationError",
]
