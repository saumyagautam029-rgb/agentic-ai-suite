from typing import Any


class AppError(Exception):
    """Base exception for application-level errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "APP_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ConfigurationError(AppError):
    """Raised when configuration or secrets are missing or invalid."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="CONFIG_ERROR",
            status_code=500,
            details=details,
        )


class ToolExecutionError(AppError):
    """Raised when an agent or MCP tool fails during execution."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="TOOL_EXECUTION_ERROR",
            status_code=502,
            details=details,
        )


class ApprovalRequiredError(AppError):
    """Raised when a high-risk action requires human-in-the-loop approval."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message,
            code="APPROVAL_REQUIRED",
            status_code=409,
            details=details,
        )