"""
app/core/exceptions.py

Custom exception classes and global FastAPI exception handlers.

Design decisions:
  - All domain exceptions inherit from AppBaseException so callers
    can catch them as a single type if needed.
  - HTTP mapping is done only in exception handlers, keeping domain
    exceptions free of HTTP concepts.
  - Handlers return a consistent JSON envelope:
      { "detail": "...", "error_code": "...", "request_id": "..." }

Extension policy:
  Backend Developer #2 should add their own domain exceptions here
  or in a separate module that inherits from AppBaseException.
"""
import logging
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


# ─── Base Exception ──────────────────────────────────────────────────────────

class AppBaseException(Exception):
    """
    Base class for all application-specific exceptions.
    Provides a consistent interface: message + optional detail dict.
    """

    def __init__(self, message: str, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or {}


# ─── Authentication Exceptions ───────────────────────────────────────────────

class AuthenticationError(AppBaseException):
    """Raised when JWT decoding fails or credentials are invalid."""


class InvalidCredentialsError(AuthenticationError):
    """Raised when email/password combination does not match."""

    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class TokenExpiredError(AuthenticationError):
    """Raised when a JWT has expired."""

    def __init__(self) -> None:
        super().__init__("Access token has expired.")


class TokenInvalidError(AuthenticationError):
    """Raised when a JWT is malformed or tampered with."""

    def __init__(self) -> None:
        super().__init__("Access token is invalid.")


class TokenRevokedError(AuthenticationError):
    """Raised when a JWT was issued before the user's tokens were revoked
    (password change or deactivation; AUDIT-016). Maps to 401 like other auth errors."""

    def __init__(self) -> None:
        super().__init__("Access token is no longer valid. Please sign in again.")


class RateLimitExceededError(AppBaseException):
    """Raised when a rate limit is exceeded (AUDIT-015). Maps to 429 with Retry-After.
    The message is deliberately generic: no IP, email or counter details."""

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("Too many attempts. Please wait and try again later.")
        self.retry_after_seconds = retry_after_seconds


class InvalidCurrentPasswordError(AppBaseException):
    """Raised when a password change supplies a wrong current password.
    400, not 401: the session itself is valid and must not be logged out."""

    def __init__(self) -> None:
        super().__init__("The current password is incorrect.")


# ─── Authorization Exceptions ────────────────────────────────────────────────

class PermissionDeniedError(AppBaseException):
    """Raised when an authenticated user lacks the required role."""

    def __init__(self, required_role: str | None = None) -> None:
        msg = "You do not have permission to access this resource."
        if required_role:
            msg = f"This resource requires the '{required_role}' role."
        super().__init__(msg)


# ─── User Exceptions ────────────────────────────────────────────────────────

class UserNotFoundError(AppBaseException):
    """Raised when a user lookup returns no result."""

    def __init__(self, identifier: str = "") -> None:
        super().__init__(f"User not found{': ' + identifier if identifier else '.'}")


class UserAlreadyExistsError(AppBaseException):
    """Raised when attempting to register with an email already in use."""

    def __init__(self, email: str) -> None:
        super().__init__(f"A user with email '{email}' already exists.")


class UserInactiveError(AppBaseException):
    """Raised when an inactive user attempts to authenticate."""

    def __init__(self) -> None:
        super().__init__("This account has been deactivated.")


class LastActiveAdminError(AppBaseException):
    """Raised when an operation would leave the system without an active ADMIN."""

    def __init__(self) -> None:
        super().__init__(
            "This change would leave the system without an active administrator. "
            "Promote or activate another ADMIN first."
        )


class AdminBootstrapError(AppBaseException):
    """Raised when the initial-administrator bootstrap cannot proceed safely."""


# ─── Traffic Camera Exceptions ────────────────────────────────────────────────

class CameraNotFoundError(AppBaseException):
    """Raised when a traffic camera lookup returns no result."""

    def __init__(self, camera_id: object = "") -> None:
        super().__init__(f"Traffic camera {camera_id} not found.")


class CameraInUseError(AppBaseException):
    """Raised when a camera cannot be deleted because segments reference it."""

    def __init__(self, camera_id: object = "") -> None:
        super().__init__(
            f"Camera {camera_id} is assigned to active segments and cannot be deleted."
        )


# ─── Traffic Segment Exceptions ────────────────────────────────────────────────

class SegmentNotFoundError(AppBaseException):
    """Raised when a traffic segment lookup returns no result."""

    def __init__(self, segment_id: object = "") -> None:
        super().__init__(f"Traffic segment {segment_id} not found.")


class SegmentHasActiveAlertsError(AppBaseException):
    """Raised when attempting to delete a segment that has active alerts."""

    def __init__(self, segment_id: object = "") -> None:
        super().__init__(f"Traffic segment {segment_id} has active alerts and cannot be deleted.")


# ─── Traffic Reading Exceptions ────────────────────────────────────────────────

class ReadingNotFoundError(AppBaseException):
    """Raised when a traffic reading lookup returns no result."""

    def __init__(self, reading_id: object = "") -> None:
        super().__init__(f"Traffic reading {reading_id} not found.")


class DuplicateReadingError(AppBaseException):
    """A reading with the same segment and recorded_at already exists. 409."""

    def __init__(self, segment_id: object, recorded_at: object) -> None:
        super().__init__(f"A reading for segment {segment_id} at {recorded_at} already exists.")


class InvalidReadingTimeError(AppBaseException):
    """Raised when a reading time is in the future."""

    def __init__(self) -> None:
        super().__init__("Reading recorded_at cannot be in the future.")


class InvalidDateRangeError(AppBaseException):
    """Raised when an end date is before a start date."""

    def __init__(self) -> None:
        super().__init__("The 'from_dt' must be before 'to_dt'.")


# ─── Traffic Alert Exceptions ──────────────────────────────────────────────────

class AlertNotFoundError(AppBaseException):
    """Raised when a traffic alert lookup returns no result."""

    def __init__(self, alert_id: object = "") -> None:
        super().__init__(f"Traffic alert {alert_id} not found.")


class AlertNotActiveError(AppBaseException):
    """Raised when attempting to resolve or dismiss an alert that is not active."""

    def __init__(self, alert_id: object = "") -> None:
        super().__init__(f"Traffic alert {alert_id} is not in ACTIVE state.")


# ─── Traffic Prediction Exceptions ─────────────────────────────────────────────

class PredictionNotFoundError(AppBaseException):
    """Raised when a traffic prediction lookup returns no result."""

    def __init__(self, prediction_id: object = "") -> None:
        super().__init__(f"Prediction {prediction_id} not found.")


class PredictionNotPendingError(AppBaseException):
    """Raised when attempting to complete/fail a prediction that is not PENDING."""

    def __init__(self, prediction_id: object = "") -> None:
        super().__init__(f"Prediction {prediction_id} is not in PENDING status.")


class PredictionTimeInPastError(AppBaseException):
    """Raised when a prediction is scheduled for the past."""

    def __init__(self) -> None:
        super().__init__("prediction_for must be a future timestamp.")


class UnsupportedForecastHorizonError(AppBaseException):
    """The models exist only for 15, 30 and 60 minutes; other horizons used to be
    silently answered by the nearest model but labelled with the requested time. 422."""

    def __init__(self, requested: int, supported: tuple[int, ...]) -> None:
        super().__init__(
            f"Unsupported forecast horizon: {requested} minutes. Supported horizons: "
            f"{', '.join(str(h) for h in supported)} minutes."
        )


class ForecastModelsUnavailableError(AppBaseException):
    """The forecast models could not be loaded (missing or incompatible artifacts). 503."""

    def __init__(self) -> None:
        super().__init__("Forecasting is temporarily unavailable: the prediction models are not loaded.")


class InsufficientReadingsError(AppBaseException):
    """Raised when not enough historical readings exist to run ML inference."""

    def __init__(self, segment_id: object, actual: int, required: int, reason: str | None = None) -> None:
        super().__init__(
            reason
            or (
                f"Insufficient readings for segment {segment_id}: "
                f"{actual} available, {required} required."
            )
        )
        self.actual = actual
        self.required = required


# ─── Route Exceptions ──────────────────────────────────────────────────────────

class RouteNotFoundError(AppBaseException):
    """Raised when a route lookup returns no result."""

    def __init__(self, route_id: object = "") -> None:
        super().__init__(f"Route {route_id} not found.")


class RouteSequenceConflictError(AppBaseException):
    """Raised when a segment sequence_order is already taken in a route."""

    def __init__(self, route_id: object = "", order: int = 0) -> None:
        super().__init__(
            f"Sequence order {order} is already taken in route {route_id}."
        )


class RouteSegmentAlreadyPresentError(RouteSequenceConflictError):
    """Raised when a segment is added to a route it already belongs to (AUDIT-024). 409."""

    def __init__(self, route_id: object, segment_id: object) -> None:
        AppBaseException.__init__(self, f"Segment {segment_id} is already part of route {route_id}.")


class RouteNotContiguousError(AppBaseException):
    """Raised when ROUTE_CONTIGUITY_MAX_GAP_KM is set and a segment does not connect
    to its neighbours in the route (AUDIT-024). 422."""


class SegmentNotInRouteError(AppBaseException):
    """Raised when a segment is not part of the specified route."""

    def __init__(self, route_id: object = "", segment_id: object = "") -> None:
        super().__init__(
            f"Segment {segment_id} is not part of route {route_id}."
        )


class NoViableRouteError(AppBaseException):
    """Raised when no comparable routes can be found for comparison."""

    def __init__(self) -> None:
        super().__init__("No viable routes could be found for comparison.")


# ─── Analytics Exceptions ──────────────────────────────────────────────────────

class AnalyticsRangeExceededError(AppBaseException):
    """Raised when requested analytics date range exceeds allowed limits."""

    def __init__(self, max_days: int) -> None:
        super().__init__(f"Date range exceeds the maximum allowed {max_days} days.")


class AnalyticsInvalidBucketError(AppBaseException):
    """Raised when an invalid time bucket is requested for analytics."""

    def __init__(self, bucket_minutes: int) -> None:
        super().__init__(
            f"Invalid bucket_minutes: {bucket_minutes}. Allowed values are 5, 15, 30, 60."
        )


class AnalyticsResultLimitError(AppBaseException):
    """Raised when an analytics request would produce too many result rows."""

    def __init__(self, max_buckets: int) -> None:
        super().__init__(
            f"Requested range and bucket size would return more than {max_buckets} buckets. "
            "Use a shorter date range or a larger bucket_minutes value."
        )


# ─── External / Maps Exceptions ────────────────────────────────────────────────

class ExternalAPIError(AppBaseException):
    """Raised when an external API call fails."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(f"External API error [{provider}]: {message}")
        self.provider = provider


class MapsProviderError(ExternalAPIError):
    """Raised when the Maps/Routing provider returns an error or is unavailable."""

    def __init__(self, message: str) -> None:
        super().__init__(provider="OSRM", message=message)


# ─── Exception Handlers ──────────────────────────────────────────────────────

def _error_response(
    request: Request,
    status_code: int,
    detail: str,
    error_code: str = "ERROR",
) -> JSONResponse:
    """Build a standardized error JSON response."""
    request_id = getattr(request.state, "request_id", str(uuid4()))
    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "error_code": error_code,
            "request_id": request_id,
        },
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Catch FastAPI/Starlette HTTP exceptions and reformat them."""
    logger.warning(
        "HTTP %d | %s %s | %s",
        exc.status_code,
        request.method,
        request.url.path,
        exc.detail,
    )
    return _error_response(request, exc.status_code, str(exc.detail), "HTTP_ERROR")


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Catch Pydantic validation errors and return a 422 with structured details."""
    errors = exc.errors()
    logger.warning(
        "Validation error | %s %s | %d field(s) invalid",
        request.method,
        request.url.path,
        len(errors),
    )
    formatted_errors = [
        {
            "field": " -> ".join(str(loc) for loc in err["loc"]),
            "message": err["msg"],
            "type": err["type"],
        }
        for err in errors
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Request validation failed.",
            "error_code": "VALIDATION_ERROR",
            "errors": formatted_errors,
            "request_id": getattr(request.state, "request_id", str(uuid4())),
        },
    )


async def authentication_error_handler(
    request: Request, exc: AuthenticationError
) -> JSONResponse:
    """Map AuthenticationError -> 401 Unauthorized."""
    logger.warning("Auth error | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_401_UNAUTHORIZED, exc.message, "UNAUTHORIZED")


async def permission_denied_handler(
    request: Request, exc: PermissionDeniedError
) -> JSONResponse:
    """Map PermissionDeniedError -> 403 Forbidden."""
    logger.warning("Permission denied | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_403_FORBIDDEN, exc.message, "FORBIDDEN")


async def user_not_found_handler(request: Request, exc: UserNotFoundError) -> JSONResponse:
    """Map UserNotFoundError -> 404 Not Found."""
    logger.warning("User not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "NOT_FOUND")


async def user_already_exists_handler(
    request: Request, exc: UserAlreadyExistsError
) -> JSONResponse:
    """Map UserAlreadyExistsError -> 409 Conflict."""
    logger.warning("User already exists | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "CONFLICT")


async def user_inactive_handler(request: Request, exc: UserInactiveError) -> JSONResponse:
    """Map UserInactiveError -> 403 Forbidden."""
    logger.warning("User inactive | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(
        request, status.HTTP_403_FORBIDDEN, exc.message, "ACCOUNT_INACTIVE"
    )


async def unsupported_horizon_handler(request: Request, exc: UnsupportedForecastHorizonError) -> JSONResponse:
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "UNSUPPORTED_FORECAST_HORIZON")


async def forecast_models_unavailable_handler(request: Request, exc: ForecastModelsUnavailableError) -> JSONResponse:
    logger.error("Forecast requested but models are not loaded | %s %s", request.method, request.url.path)
    return _error_response(request, status.HTTP_503_SERVICE_UNAVAILABLE, exc.message, "FORECAST_UNAVAILABLE")


async def duplicate_reading_handler(request: Request, exc: DuplicateReadingError) -> JSONResponse:
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "DUPLICATE_READING")


async def integrity_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Map database integrity violations (unique/foreign-key conflicts, usually a
    concurrent duplicate) to 409 instead of an opaque 500 (AUDIT-025). The
    database message is logged, never returned.
    """
    logger.warning("Integrity conflict | %s %s | %s", request.method, request.url.path, type(exc).__name__)
    return _error_response(
        request,
        status.HTTP_409_CONFLICT,
        "The request conflicts with the current state of the data (it may have been changed "
        "concurrently). Refresh and try again.",
        "CONFLICT",
    )


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceededError) -> JSONResponse:
    """Map RateLimitExceededError -> 429 Too Many Requests with Retry-After."""
    response = _error_response(request, status.HTTP_429_TOO_MANY_REQUESTS, exc.message, "RATE_LIMITED")
    response.headers["Retry-After"] = str(exc.retry_after_seconds)
    return response


async def invalid_current_password_handler(
    request: Request, exc: InvalidCurrentPasswordError
) -> JSONResponse:
    """Map InvalidCurrentPasswordError -> 400 Bad Request."""
    logger.warning("Password change rejected | %s %s", request.method, request.url.path)
    return _error_response(
        request, status.HTTP_400_BAD_REQUEST, exc.message, "INVALID_CURRENT_PASSWORD"
    )


async def last_active_admin_handler(request: Request, exc: LastActiveAdminError) -> JSONResponse:
    """Map LastActiveAdminError -> 409 Conflict."""
    logger.warning("Last active admin protected | %s %s", request.method, request.url.path)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "LAST_ACTIVE_ADMIN")


async def analytics_result_limit_handler(request: Request, exc: "AnalyticsResultLimitError") -> JSONResponse:
    """Map AnalyticsResultLimitError -> 422 Unprocessable Entity."""
    logger.warning("Analytics result limit | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "ANALYTICS_RESULT_LIMIT")


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unexpected exceptions. Hides internal details in production."""
    logger.exception(
        "Unhandled exception | %s %s", request.method, request.url.path, exc_info=True
    )
    return _error_response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "An unexpected internal error occurred. Please try again later.",
        "INTERNAL_SERVER_ERROR",
    )


async def camera_not_found_handler(request: Request, exc: CameraNotFoundError) -> JSONResponse:
    """Map CameraNotFoundError -> 404 Not Found."""
    logger.warning("Camera not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "CAMERA_NOT_FOUND")


async def camera_in_use_handler(request: Request, exc: CameraInUseError) -> JSONResponse:
    """Map CameraInUseError -> 409 Conflict."""
    logger.warning("Camera in use | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "CAMERA_IN_USE")


async def segment_not_found_handler(request: Request, exc: SegmentNotFoundError) -> JSONResponse:
    """Map SegmentNotFoundError -> 404 Not Found."""
    logger.warning("Segment not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "SEGMENT_NOT_FOUND")


async def segment_has_active_alerts_handler(request: Request, exc: SegmentHasActiveAlertsError) -> JSONResponse:
    """Map SegmentHasActiveAlertsError -> 400 Bad Request."""
    logger.warning("Segment has active alerts | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_400_BAD_REQUEST, exc.message, "SEGMENT_HAS_ACTIVE_ALERTS")


async def reading_not_found_handler(request: Request, exc: ReadingNotFoundError) -> JSONResponse:
    """Map ReadingNotFoundError -> 404 Not Found."""
    logger.warning("Reading not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "READING_NOT_FOUND")


async def invalid_reading_time_handler(request: Request, exc: InvalidReadingTimeError) -> JSONResponse:
    """Map InvalidReadingTimeError -> 422 Unprocessable Entity."""
    logger.warning("Invalid reading time | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "INVALID_READING_TIME")


async def invalid_date_range_handler(request: Request, exc: InvalidDateRangeError) -> JSONResponse:
    """Map InvalidDateRangeError -> 422 Unprocessable Entity."""
    logger.warning("Invalid date range | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "INVALID_DATE_RANGE")


async def alert_not_found_handler(request: Request, exc: AlertNotFoundError) -> JSONResponse:
    """Map AlertNotFoundError -> 404 Not Found."""
    logger.warning("Alert not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "ALERT_NOT_FOUND")


async def alert_not_active_handler(request: Request, exc: AlertNotActiveError) -> JSONResponse:
    """Map AlertNotActiveError -> 409 Conflict."""
    logger.warning("Alert not active | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "ALERT_NOT_ACTIVE")


async def prediction_not_found_handler(request: Request, exc: PredictionNotFoundError) -> JSONResponse:
    """Map PredictionNotFoundError -> 404 Not Found."""
    logger.warning("Prediction not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "PREDICTION_NOT_FOUND")


async def prediction_not_pending_handler(request: Request, exc: PredictionNotPendingError) -> JSONResponse:
    """Map PredictionNotPendingError -> 409 Conflict."""
    logger.warning("Prediction not pending | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "PREDICTION_NOT_PENDING")


async def prediction_time_in_past_handler(request: Request, exc: PredictionTimeInPastError) -> JSONResponse:
    """Map PredictionTimeInPastError -> 422 Unprocessable Entity."""
    logger.warning("Prediction time in past | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "PREDICTION_TIME_IN_PAST")


async def insufficient_readings_handler(request: Request, exc: InsufficientReadingsError) -> JSONResponse:
    """Map InsufficientReadingsError -> 422 Unprocessable Entity."""
    logger.warning("Insufficient readings | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "INSUFFICIENT_READINGS")


async def route_not_found_handler(request: Request, exc: RouteNotFoundError) -> JSONResponse:
    """Map RouteNotFoundError -> 404 Not Found."""
    logger.warning("Route not found | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "ROUTE_NOT_FOUND")


async def route_not_contiguous_handler(request: Request, exc: RouteNotContiguousError) -> JSONResponse:
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "ROUTE_NOT_CONTIGUOUS")


async def route_sequence_conflict_handler(request: Request, exc: RouteSequenceConflictError) -> JSONResponse:
    """Map RouteSequenceConflictError -> 409 Conflict."""
    logger.warning("Route sequence conflict | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_409_CONFLICT, exc.message, "ROUTE_SEQUENCE_CONFLICT")


async def segment_not_in_route_handler(request: Request, exc: SegmentNotInRouteError) -> JSONResponse:
    """Map SegmentNotInRouteError -> 404 Not Found."""
    logger.warning("Segment not in route | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_404_NOT_FOUND, exc.message, "SEGMENT_NOT_IN_ROUTE")


async def no_viable_route_handler(request: Request, exc: NoViableRouteError) -> JSONResponse:
    """Map NoViableRouteError -> 422 Unprocessable Entity."""
    logger.warning("No viable route | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "NO_VIABLE_ROUTE")


async def analytics_range_exceeded_handler(request: Request, exc: AnalyticsRangeExceededError) -> JSONResponse:
    """Map AnalyticsRangeExceededError -> 422 Unprocessable Entity."""
    logger.warning("Analytics range exceeded | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "ANALYTICS_RANGE_EXCEEDED")


async def analytics_invalid_bucket_handler(request: Request, exc: AnalyticsInvalidBucketError) -> JSONResponse:
    """Map AnalyticsInvalidBucketError -> 422 Unprocessable Entity."""
    logger.warning("Analytics invalid bucket | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message, "ANALYTICS_INVALID_BUCKET")


async def external_api_error_handler(request: Request, exc: ExternalAPIError) -> JSONResponse:
    """Map ExternalAPIError -> 502 Bad Gateway."""
    logger.error("External API error | %s %s | %s", request.method, request.url.path, exc.message)
    return _error_response(request, status.HTTP_502_BAD_GATEWAY, exc.message, "EXTERNAL_API_ERROR")


def register_exception_handlers(app: FastAPI) -> None:
    """
    Register all exception handlers on the FastAPI app.

    Called once in main.py during app factory setup.
    """
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(AuthenticationError, authentication_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(PermissionDeniedError, permission_denied_handler)  # type: ignore[arg-type]
    app.add_exception_handler(UserNotFoundError, user_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(UserAlreadyExistsError, user_already_exists_handler)  # type: ignore[arg-type]
    app.add_exception_handler(UserInactiveError, user_inactive_handler)  # type: ignore[arg-type]
    app.add_exception_handler(LastActiveAdminError, last_active_admin_handler)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidCurrentPasswordError, invalid_current_password_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RateLimitExceededError, rate_limit_exceeded_handler)  # type: ignore[arg-type]
    app.add_exception_handler(UnsupportedForecastHorizonError, unsupported_horizon_handler)  # type: ignore[arg-type]
    app.add_exception_handler(DuplicateReadingError, duplicate_reading_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ForecastModelsUnavailableError, forecast_models_unavailable_handler)  # type: ignore[arg-type]
    from sqlalchemy.exc import IntegrityError  # noqa: PLC0415

    app.add_exception_handler(IntegrityError, integrity_error_handler)  # type: ignore[arg-type]
    # ── Camera exceptions ─────────────────────────────────────────────────────
    app.add_exception_handler(CameraNotFoundError, camera_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(CameraInUseError, camera_in_use_handler)  # type: ignore[arg-type]
    # ── Segment exceptions ────────────────────────────────────────────────────
    app.add_exception_handler(SegmentNotFoundError, segment_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(SegmentHasActiveAlertsError, segment_has_active_alerts_handler)  # type: ignore[arg-type]
    # ── Reading exceptions ────────────────────────────────────────────────────
    app.add_exception_handler(ReadingNotFoundError, reading_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidReadingTimeError, invalid_reading_time_handler)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidDateRangeError, invalid_date_range_handler)  # type: ignore[arg-type]
    # ── Alert exceptions ──────────────────────────────────────────────────────
    app.add_exception_handler(AlertNotFoundError, alert_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(AlertNotActiveError, alert_not_active_handler)  # type: ignore[arg-type]
    # ── Prediction exceptions ─────────────────────────────────────────────────
    app.add_exception_handler(PredictionNotFoundError, prediction_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(PredictionNotPendingError, prediction_not_pending_handler)  # type: ignore[arg-type]
    app.add_exception_handler(PredictionTimeInPastError, prediction_time_in_past_handler)  # type: ignore[arg-type]
    app.add_exception_handler(InsufficientReadingsError, insufficient_readings_handler)  # type: ignore[arg-type]
    # ── Route exceptions ──────────────────────────────────────────────────────
    app.add_exception_handler(RouteNotFoundError, route_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RouteSequenceConflictError, route_sequence_conflict_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RouteNotContiguousError, route_not_contiguous_handler)  # type: ignore[arg-type]
    app.add_exception_handler(SegmentNotInRouteError, segment_not_in_route_handler)  # type: ignore[arg-type]
    app.add_exception_handler(NoViableRouteError, no_viable_route_handler)  # type: ignore[arg-type]
    # ── Analytics exceptions ──────────────────────────────────────────────────
    app.add_exception_handler(AnalyticsRangeExceededError, analytics_range_exceeded_handler)  # type: ignore[arg-type]
    app.add_exception_handler(AnalyticsInvalidBucketError, analytics_invalid_bucket_handler)  # type: ignore[arg-type]
    app.add_exception_handler(AnalyticsResultLimitError, analytics_result_limit_handler)  # type: ignore[arg-type]
    # ── External API exceptions ───────────────────────────────────────────────
    app.add_exception_handler(ExternalAPIError, external_api_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)  # type: ignore[arg-type]
