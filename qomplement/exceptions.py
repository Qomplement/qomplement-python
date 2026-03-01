"""Qomplement SDK exceptions."""


class QomplementError(Exception):
    """Base exception for all Qomplement SDK errors."""

    def __init__(self, message: str, status_code: int = None, response: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class AuthenticationError(QomplementError):
    """Raised when the API key is invalid or missing."""
    pass


class RateLimitError(QomplementError):
    """Raised when the rate limit is exceeded."""

    def __init__(self, message: str, retry_after: int = None, **kwargs):
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class NotFoundError(QomplementError):
    """Raised when a resource (job, file) is not found."""
    pass


class ValidationError(QomplementError):
    """Raised when the request is invalid (bad file format, missing params)."""
    pass


class TimeoutError(QomplementError):
    """Raised when a job takes too long to complete."""
    pass
