from enum import StrEnum
from uuid import UUID


class Dependency(StrEnum):
    STORE = "store"
    HUMAN_CHECK = "human_check"
    CONFIGURATION = "configuration"
    CLIENT_ADDRESS = "client_address"
    TELEGRAM = "telegram"


class ApplicationError(Exception):
    pass


class HumanCheckFailedError(ApplicationError):
    pass


class NotificationFailedError(ApplicationError):
    pass


class RateLimitedError(ApplicationError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(f"retry after {retry_after_seconds}s")
        self.retry_after_seconds = retry_after_seconds


class DependencyUnavailableError(ApplicationError):
    def __init__(
        self, dependency: Dependency, operation: str | None = None, cause: str | None = None
    ) -> None:
        super().__init__(dependency.value)
        self.dependency = dependency
        self.operation = operation
        self.cause = cause
        self.reason: str | None = None
        self.detail: str | None = None
        self.review_id: str | None = None

    @property
    def log_fields(self) -> dict[str, str]:
        fields = {
            "operation": self.operation,
            "error": self.cause,
            "reason": self.reason,
            "detail": self.detail,
            "review_id": self.review_id,
        }
        return {name: value for name, value in fields.items() if value is not None}


class StoreUnreachableError(DependencyUnavailableError):
    def __init__(self, operation: str | None = None, cause: str | None = None) -> None:
        super().__init__(Dependency.STORE, operation, cause)


class HumanCheckUnavailableError(DependencyUnavailableError):
    def __init__(
        self, operation: str, reason: str, cause: str | None = None, detail: str | None = None
    ) -> None:
        super().__init__(Dependency.HUMAN_CHECK, operation, cause)
        self.reason = reason
        self.detail = detail


class DamagedRecordError(DependencyUnavailableError):
    def __init__(self, operation: str, reason: str, cause: str, review_id: UUID) -> None:
        super().__init__(Dependency.STORE, operation, cause)
        self.reason = reason
        self.review_id = str(review_id)
