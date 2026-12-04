"""Security headers and upload size guard middleware."""
from __future__ import annotations

from typing import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse

from core.exceptions import ServiceError

DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class MaxUploadSizeMiddleware:
    """Reject oversized POST uploads early via Content-Length (10 MB + 64 KB overhead)."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response
        self.max_content_length = (
            getattr(settings, "MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES) + 64 * 1024
        )

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.method == "POST":
            length = request.META.get("CONTENT_LENGTH", "")
            if str(length).isdigit() and int(length) > self.max_content_length:
                err = ServiceError("PHOTO_TOO_LARGE")
                return JsonResponse(err.to_dict(), status=err.status)
        return self.get_response(request)


class SecurityHeadersMiddleware:
    """Apply protective HTTP response headers and strict CSP (except Django Admin)."""

    CSP = (
        "default-src 'self'; "
        "img-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'"
    )

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        path = request.path

        response["X-Content-Type-Options"] = "nosniff"
        # Use same-origin so Chromium sends proper Origin header on same-origin CSRF form POSTs
        # (no-referrer causes Origin: null which Django 5.2 CsrfViewMiddleware rejects with 403).
        response["Referrer-Policy"] = "same-origin"

        if not path.startswith("/admin/"):
            response["Content-Security-Policy"] = self.CSP

        if path.startswith("/static/"):
            response["Cache-Control"] = "no-cache"
        else:
            response["Cache-Control"] = "no-store"

        return response
