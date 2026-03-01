"""Qomplement API client."""

import os
import time
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Optional, Union

import requests as _requests

from qomplement.types import (
    ExtractResult,
    FillPDFResult,
    FillExcelResult,
    FieldDetail,
    Job,
    UsageInfo,
)
from qomplement.exceptions import (
    QomplementError,
    AuthenticationError,
    RateLimitError,
    NotFoundError,
    ValidationError,
    TimeoutError,
)

DEFAULT_BASE_URL = "https://developer-api.qomplement.com"
DEFAULT_POLL_INTERVAL = 2  # seconds
DEFAULT_MAX_WAIT = 600  # 10 minutes


class Qomplement:
    """
    Qomplement StructDatafy API client.

    Args:
        api_key: Your API key (starts with sd_ or qd_).
        base_url: API base URL. Defaults to https://developer-api.qomplement.com
        timeout: Request timeout in seconds. Defaults to 300.
        max_wait: Maximum time to wait for async jobs in seconds. Defaults to 600.

    Usage:
        client = Qomplement("sd_your_api_key")
        result = client.extract("document.pdf")
        print(result.fields)
    """

    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        timeout: int = 300,
        max_wait: int = DEFAULT_MAX_WAIT,
    ):
        self.api_key = api_key or os.environ.get("QOMPLEMENT_API_KEY", "")
        if not self.api_key:
            raise AuthenticationError(
                "API key is required. Pass it directly or set QOMPLEMENT_API_KEY environment variable."
            )

        self.base_url = (base_url or os.environ.get("QOMPLEMENT_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.timeout = timeout
        self.max_wait = max_wait

        self._session = _requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": "qomplement-python/0.1.0",
        })

    # ------------------------------------------------------------------
    # Extract
    # ------------------------------------------------------------------

    def extract(
        self,
        file: Union[str, Path, BinaryIO, bytes],
        *,
        filename: str = None,
        model: str = None,
        schema: Union[str, List[Dict]] = None,
        output_format: str = "json",
        detail: bool = False,
        chunk_size: int = None,
        chunk_overlap: int = 0,
        wait: bool = True,
    ) -> Union[ExtractResult, Job]:
        """
        Extract structured data from a document.

        Args:
            file: File path, file object, or raw bytes.
            filename: Override filename (required if passing bytes).
            model: OCR model to use. Default: qomplement-OCR-v1.
            schema: JSON schema of target fields for guided extraction.
            output_format: Output format (json, csv, xml).
            detail: Include full AI extraction detail (entities, summary).
            chunk_size: Split OCR text into chunks of this many characters.
            chunk_overlap: Overlap between chunks.
            wait: If True (default), waits for async jobs to complete.

        Returns:
            ExtractResult with extracted fields, tables, and metadata.
            If wait=False and the job is async, returns a Job object.
        """
        file_obj, fname = self._prepare_file(file, filename)

        try:
            data = {}
            if model:
                data["model"] = model
            if schema:
                data["schema"] = schema if isinstance(schema, str) else __import__("json").dumps(schema)
            if output_format != "json":
                data["output_format"] = output_format
            if detail:
                data["detail"] = "true"
            if chunk_size:
                data["chunk_size"] = str(chunk_size)
            if chunk_overlap:
                data["chunk_overlap"] = str(chunk_overlap)

            resp = self._request(
                "POST", "/v1/extract",
                files={"file": (fname, file_obj)},
                data=data,
            )
        finally:
            if hasattr(file_obj, "close") and file_obj is not file:
                file_obj.close()

        result = resp.get("result")
        status = resp.get("status")

        # Async job — poll until done
        if status == "processing" and wait:
            job_id = resp["id"]
            result = self._wait_for_job(job_id)
        elif status == "processing":
            return Job(
                id=resp["id"],
                type="extract",
                status="processing",
                created_at=resp.get("created_at"),
            )

        return self._parse_extract_result(result, resp.get("id"))

    # ------------------------------------------------------------------
    # Fill PDF
    # ------------------------------------------------------------------

    def fill_pdf(
        self,
        target: Union[str, Path, BinaryIO, bytes],
        *,
        source: Union[str, Path, BinaryIO, bytes, List] = None,
        instructions: str = None,
        field_mappings: Dict[str, Any] = None,
        flatten: bool = True,
        model: str = None,
        target_filename: str = None,
        source_filename: str = None,
        wait: bool = True,
    ) -> Union[FillPDFResult, Job]:
        """
        Fill a PDF form using source documents, instructions, or explicit mappings.

        Args:
            target: Target PDF form to fill (file path, file object, or bytes).
            source: Source document(s) to extract data from.
            instructions: Natural language instructions (e.g. "Fill name as John Doe").
            field_mappings: Explicit field-value mappings {"field_name": "value"}.
            flatten: Flatten the filled PDF (default True).
            model: OCR model for source document processing.
            target_filename: Override target filename.
            source_filename: Override source filename.
            wait: If True (default), waits for async jobs to complete.

        Returns:
            FillPDFResult with the filled PDF bytes and metadata.
        """
        if not source and not instructions and not field_mappings:
            raise ValidationError("Provide at least one of: source, instructions, or field_mappings")

        target_obj, target_name = self._prepare_file(target, target_filename or "target.pdf")

        files = {"target_pdf": (target_name, target_obj)}
        data = {"flatten": "true" if flatten else "false"}

        if model:
            data["model"] = model
        if instructions:
            data["instructions"] = instructions
        if field_mappings:
            data["field_mappings"] = __import__("json").dumps(field_mappings)

        # Handle source files
        source_objs = []
        if source:
            if isinstance(source, list):
                for s in source:
                    obj, name = self._prepare_file(s)
                    source_objs.append(obj)
                    files[f"source_files"] = (name, obj)
            else:
                obj, name = self._prepare_file(source, source_filename)
                source_objs.append(obj)
                files["source_files"] = (name, obj)

        try:
            resp = self._request("POST", "/v1/fill/pdf", files=files, data=data)
        finally:
            if hasattr(target_obj, "close") and target_obj is not target:
                target_obj.close()
            for obj in source_objs:
                if hasattr(obj, "close"):
                    obj.close()

        status = resp.get("status")

        if status == "processing" and wait:
            job_result = self._wait_for_job(resp["id"])
            return self._download_fill_result(resp["id"], "pdf", job_result)
        elif status == "processing":
            return Job(id=resp["id"], type="fill_pdf", status="processing", created_at=resp.get("created_at"))

        return self._download_fill_result(resp["id"], "pdf", resp.get("result"))

    # ------------------------------------------------------------------
    # Fill Excel
    # ------------------------------------------------------------------

    def fill_excel(
        self,
        target: Union[str, Path, BinaryIO, bytes],
        *,
        source: Union[str, Path, BinaryIO, bytes, List] = None,
        instructions: str = None,
        fill_mode: str = "smart",
        model: str = None,
        target_filename: str = None,
        source_filename: str = None,
        wait: bool = True,
    ) -> Union[FillExcelResult, Job]:
        """
        Fill an Excel template using source documents or instructions.

        Args:
            target: Target Excel template to fill.
            source: Source document(s) to extract data from.
            instructions: Natural language instructions.
            fill_mode: Fill mode: "smart" (AI decides), "append", or "overwrite".
            model: OCR model for source document processing.
            target_filename: Override target filename.
            source_filename: Override source filename.
            wait: If True (default), waits for async jobs to complete.

        Returns:
            FillExcelResult with the filled Excel bytes and metadata.
        """
        if not source and not instructions:
            raise ValidationError("Provide at least one of: source or instructions")

        target_obj, target_name = self._prepare_file(target, target_filename or "target.xlsx")

        files = {"target_excel": (target_name, target_obj)}
        data = {"fill_mode": fill_mode}

        if model:
            data["model"] = model
        if instructions:
            data["instructions"] = instructions

        source_objs = []
        if source:
            if isinstance(source, list):
                for s in source:
                    obj, name = self._prepare_file(s)
                    source_objs.append(obj)
                    files["source_files"] = (name, obj)
            else:
                obj, name = self._prepare_file(source, source_filename)
                source_objs.append(obj)
                files["source_files"] = (name, obj)

        try:
            resp = self._request("POST", "/v1/fill/excel", files=files, data=data)
        finally:
            if hasattr(target_obj, "close") and target_obj is not target:
                target_obj.close()
            for obj in source_objs:
                if hasattr(obj, "close"):
                    obj.close()

        status = resp.get("status")

        if status == "processing" and wait:
            job_result = self._wait_for_job(resp["id"])
            return self._download_fill_result(resp["id"], "excel", job_result)
        elif status == "processing":
            return Job(id=resp["id"], type="fill_excel", status="processing", created_at=resp.get("created_at"))

        return self._download_fill_result(resp["id"], "excel", resp.get("result"))

    # ------------------------------------------------------------------
    # Jobs
    # ------------------------------------------------------------------

    def get_job(self, job_id: str) -> Job:
        """Get the status of a processing job."""
        resp = self._request("GET", f"/v1/jobs/{job_id}")
        return Job(
            id=resp["id"],
            type=resp["type"],
            status=resp["status"],
            progress=resp.get("progress"),
            result=resp.get("result"),
            error=resp.get("error"),
            created_at=resp.get("created_at"),
            completed_at=resp.get("completed_at"),
            processing_time_ms=resp.get("processing_time_ms"),
        )

    def list_jobs(self, status: str = None, type: str = None, limit: int = 20) -> List[Job]:
        """List your processing jobs."""
        params = {"limit": limit}
        if status:
            params["status"] = status
        if type:
            params["type"] = type
        resp = self._request("GET", "/v1/jobs", params=params)
        return [
            Job(
                id=j["id"], type=j["type"], status=j["status"],
                progress=j.get("progress"), result=j.get("result"),
                error=j.get("error"), created_at=j.get("created_at"),
                completed_at=j.get("completed_at"),
                processing_time_ms=j.get("processing_time_ms"),
            )
            for j in resp.get("jobs", [])
        ]

    def download(self, job_id: str) -> bytes:
        """Download the filled file from a completed fill job."""
        resp = self._session.get(
            f"{self.base_url}/v1/jobs/{job_id}/download",
            timeout=self.timeout,
        )
        if resp.status_code == 401:
            raise AuthenticationError("Invalid API key", status_code=401)
        if resp.status_code == 404:
            raise NotFoundError(f"Job {job_id} not found or has no downloadable file", status_code=404)
        resp.raise_for_status()
        return resp.content

    # ------------------------------------------------------------------
    # Usage
    # ------------------------------------------------------------------

    def usage(self, period: str = "current_month") -> UsageInfo:
        """Get your API usage statistics."""
        resp = self._request("GET", "/v1/usage", params={"period": period})
        return UsageInfo(
            period=resp["period"],
            requests=resp.get("requests", 0),
            pages_processed=resp.get("pages_processed", 0),
            ocr_tokens=resp.get("ocr_tokens", 0),
            structuring_tokens=resp.get("structuring_tokens", 0),
            pdfs_filled=resp.get("pdfs_filled", 0),
            excels_filled=resp.get("excels_filled", 0),
            daily_breakdown=resp.get("daily_breakdown", []),
        )

    # ------------------------------------------------------------------
    # Info
    # ------------------------------------------------------------------

    def models(self) -> List[Dict[str, Any]]:
        """List available models."""
        resp = self._request("GET", "/v1/models")
        return resp.get("models", [])

    def formats(self) -> Dict[str, Any]:
        """List supported file formats."""
        return self._request("GET", "/v1/formats")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _request(self, method: str, path: str, **kwargs) -> dict:
        """Make an API request and handle errors."""
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", self.timeout)

        resp = self._session.request(method, url, **kwargs)

        if resp.status_code == 401:
            raise AuthenticationError("Invalid API key", status_code=401)
        if resp.status_code == 403:
            raise AuthenticationError(resp.json().get("detail", "Forbidden"), status_code=403)
        if resp.status_code == 404:
            raise NotFoundError(resp.json().get("detail", "Not found"), status_code=404)
        if resp.status_code == 422:
            detail = resp.json().get("detail", "Validation error")
            raise ValidationError(str(detail), status_code=422)
        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", 60))
            raise RateLimitError("Rate limit exceeded", retry_after=retry_after, status_code=429)
        if resp.status_code >= 500:
            raise QomplementError(f"Server error: {resp.status_code}", status_code=resp.status_code)

        resp.raise_for_status()
        return resp.json()

    def _prepare_file(self, file, filename=None):
        """Normalize file input to (file_object, filename)."""
        if isinstance(file, (str, Path)):
            path = Path(file)
            if not path.exists():
                raise FileNotFoundError(f"File not found: {file}")
            return open(path, "rb"), filename or path.name
        elif isinstance(file, bytes):
            import io
            return io.BytesIO(file), filename or "file"
        else:
            # File-like object
            name = filename or getattr(file, "name", None) or "file"
            if "/" in name or "\\" in name:
                name = Path(name).name
            return file, name

    def _wait_for_job(self, job_id: str) -> dict:
        """Poll a job until completion or timeout."""
        start = time.time()
        interval = DEFAULT_POLL_INTERVAL

        while True:
            if time.time() - start > self.max_wait:
                raise TimeoutError(f"Job {job_id} did not complete within {self.max_wait}s")

            time.sleep(interval)
            job = self.get_job(job_id)

            if job.status == "completed":
                return job.result
            elif job.status == "failed":
                error = job.error or {}
                raise QomplementError(
                    error.get("message", "Job failed"),
                    response=error,
                )

            # Back off slightly for long jobs
            if time.time() - start > 30:
                interval = min(interval + 1, 5)

    def _parse_extract_result(self, result: dict, job_id: str = None) -> ExtractResult:
        """Parse raw API result into ExtractResult."""
        return ExtractResult(
            fields=result.get("fields", {}),
            tables=result.get("tables", []),
            document_type=result.get("document_type"),
            language=result.get("language"),
            confidence=result.get("confidence"),
            pages_processed=result.get("pages_processed", 0),
            processing_time_ms=result.get("processing_time_ms", 0),
            model=result.get("model"),
            detail=result.get("detail"),
            chunks=result.get("chunks"),
            job_id=job_id,
            raw=result,
        )

    def _download_fill_result(self, job_id: str, fill_type: str, result: dict):
        """Download the filled file and build result object."""
        file_bytes = self.download(job_id)

        if fill_type == "pdf":
            details = [
                FieldDetail(
                    field_name=d["field_name"],
                    value=d.get("value"),
                    source=d.get("source"),
                    confidence=d.get("confidence"),
                )
                for d in result.get("field_details", [])
            ]
            return FillPDFResult(
                file_bytes=file_bytes,
                fields_filled=result.get("fields_filled", 0),
                fields_total=result.get("fields_total", 0),
                field_details=details,
                job_id=job_id,
            )
        else:
            return FillExcelResult(
                file_bytes=file_bytes,
                cells_written=result.get("cells_written", 0),
                sheets_modified=result.get("sheets_modified", []),
                job_id=job_id,
            )
