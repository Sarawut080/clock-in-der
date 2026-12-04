"""Worker attendance views: clock-in/out page, submission, live status JSON, and photo serving."""
from __future__ import annotations

import mimetypes
from pathlib import Path

from django.http import FileResponse, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.decorators import employee_login_required
from accounts.models import Employee
from attendance.forms import ClockForm
from attendance.models import Attendance
from attendance.services import ClockService, PhotoStorage
from core.exceptions import ServiceError
from core.utils import format_thai_date, wants_json


@employee_login_required
@require_GET
def worker_view(request: HttpRequest) -> HttpResponse:
    emp: Employee = request.employee
    today = timezone.localdate()
    today_data = ClockService().me_today(emp)
    notice_error = request.session.pop("clock_notice_error", "")
    return render(
        request,
        "attendance/worker.html",
        {
            "employee": emp,
            "today_label": f"วันนี้ {format_thai_date(today)}",
            "today_data": today_data,
            "is_boss": emp.is_boss,
            "notice_error": notice_error,
        },
    )


@employee_login_required
@require_POST
def clock_submit_view(request: HttpRequest) -> HttpResponse:
    emp: Employee = request.employee
    form = ClockForm(request.POST, request.FILES)
    if not form.is_valid():
        if "photo" in form.errors:
            err = ServiceError("PHOTO_REQUIRED")
        else:
            err = ServiceError("BAD_REQUEST", "type ต้องเป็น in หรือ out")
        if wants_json(request):
            return JsonResponse(err.to_dict(), status=err.status)
        request.session["clock_notice_error"] = err.message
        return redirect("worker")

    photo_file = form.cleaned_data["photo"]
    if photo_file.size and photo_file.size > PhotoStorage.MAX_BYTES:
        err = ServiceError("PHOTO_TOO_LARGE")
        if wants_json(request):
            return JsonResponse(err.to_dict(), status=err.status)
        request.session["clock_notice_error"] = err.message
        return redirect("worker")

    content = photo_file.read(PhotoStorage.MAX_BYTES + 1)
    try:
        event = ClockService().clock(emp.id, form.cleaned_data["type"], content)
    except ServiceError as err:
        if wants_json(request):
            return JsonResponse(err.to_dict(), status=err.status)
        request.session["clock_notice_error"] = err.message
        return redirect("worker")

    local_dt = timezone.localtime(event.recorded_at)
    if wants_json(request):
        return JsonResponse(
            {
                "ok": True,
                "id": event.id,
                "type": event.type,
                "recorded_at": local_dt.isoformat(timespec="seconds"),
                "time_label": f"{local_dt:%H:%M} น.",
            },
            status=200,
        )
    return redirect("worker")


@employee_login_required
@require_GET
def me_today_json_view(request: HttpRequest) -> JsonResponse:
    data = ClockService().me_today(request.employee)
    return JsonResponse(data, status=200)


@employee_login_required
@require_GET
def photo_serve_view(request: HttpRequest, filename: str) -> HttpResponse:
    safe_name = Path(filename).name
    if not safe_name or safe_name != filename or safe_name in (".", ".."):
        return HttpResponse(status=404)

    path = PhotoStorage().resolve_path(safe_name)
    if not path.is_file():
        return HttpResponse(status=404)

    content_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(
        path.open("rb"),
        content_type=content_type or "application/octet-stream",
    )
