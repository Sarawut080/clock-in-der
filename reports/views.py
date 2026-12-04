"""Boss dashboard view."""
from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.decorators import employee_login_required
from accounts.models import Employee
from core.exceptions import ServiceError
from core.utils import format_thai_date
from reports.forms import BossFilterForm
from reports.services import ReportService


@employee_login_required
@require_GET
def boss_dashboard_view(request: HttpRequest) -> HttpResponse:
    emp: Employee = request.employee
    employees = list(Employee.objects.all().order_by("name", "id"))
    form = BossFilterForm(request.GET or None)
    notice_error = ""
    rows: list[dict] = []
    kpi = {"ok": 0, "short": 0, "incomplete": 0}
    today = timezone.localdate()
    start, end = today, today

    if not request.GET:
        # Default view: today, all employees
        form = BossFilterForm(initial={"period": "today"})
        report = ReportService().build_report(today, today, None)
        rows = report["rows"]
        kpi = report["kpi"]
    elif form.is_valid():
        start, end = form.resolve_date_range(today=today)
        selected_emp: Employee | None = form.cleaned_data.get("employee_id")
        try:
            report = ReportService().build_report(
                start,
                end,
                selected_emp.id if selected_emp else None,
            )
            rows = report["rows"]
            kpi = report["kpi"]
        except ServiceError as err:
            notice_error = err.message
    else:
        if form.non_field_errors():
            notice_error = str(form.non_field_errors()[0])

    for row in rows:
        for ev in row["events"]:
            ev["photo_url"] = reverse("photo_serve", args=[ev["photo_path"]])

    if start == end:
        result_title = f"สรุปวันที่ {format_thai_date(start)}"
    else:
        result_title = f"สรุปวันที่ {format_thai_date(start)} – {format_thai_date(end)}"

    return render(
        request,
        "reports/boss.html",
        {
            "employee": emp,
            "form": form,
            "employees": employees,
            "result_title": result_title,
            "kpi": kpi,
            "rows": rows,
            "notice_error": notice_error,
        },
    )
