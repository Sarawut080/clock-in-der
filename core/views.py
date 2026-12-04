"""Core views: health check and 403 permission denied handler."""
from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


@require_GET
def health_view(request: HttpRequest) -> JsonResponse:
    """Health check endpoint for monitoring and readiness probes."""
    return JsonResponse({"ok": True, "status": "healthy"}, status=200)


def permission_denied_view(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    """Render standardized 403 Forbidden page."""
    return render(
        request,
        "core/403.html",
        {"employee": getattr(request, "employee", None)},
        status=403,
    )
