"""Django Form for boss dashboard report filters."""
from __future__ import annotations

import datetime as dt

from django import forms
from django.utils import timezone

from accounts.models import Employee
from reports.services import MAX_REPORT_DAYS


class BossFilterForm(forms.Form):
    PERIOD_CHOICES = [
        ("today", "วันนี้"),
        ("yesterday", "เมื่อวาน"),
        ("week", "7 วันล่าสุด"),
        ("month", "30 วันล่าสุด"),
        ("custom", "กำหนดเอง"),
    ]

    period = forms.ChoiceField(
        choices=PERIOD_CHOICES,
        required=False,
        initial="today",
        widget=forms.Select(attrs={"id": "period"}),
    )
    employee_id = forms.ModelChoiceField(
        queryset=Employee.objects.all().order_by("name", "id"),
        required=False,
        empty_label="พนักงานทุกคน",
        widget=forms.Select(attrs={"id": "employee"}),
    )
    date_from = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "id": "date-from"}),
    )
    date_to = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "id": "date-to"}),
    )

    def resolve_date_range(self, today: dt.date | None = None) -> tuple[dt.date, dt.date]:
        """Resolve (start_date, end_date) from cleaned filter parameters."""
        ref_today = today or timezone.localdate()
        period = self.cleaned_data.get("period") or "today"
        if period == "yesterday":
            yday = ref_today - dt.timedelta(days=1)
            return yday, yday
        if period == "week":
            return ref_today - dt.timedelta(days=6), ref_today
        if period == "month":
            return ref_today - dt.timedelta(days=29), ref_today
        if period == "custom":
            start = self.cleaned_data.get("date_from") or ref_today
            end = self.cleaned_data.get("date_to") or start
            return start, end
        return ref_today, ref_today

    def clean(self) -> dict:
        cleaned_data = super().clean()
        period = cleaned_data.get("period") or "today"
        if period == "custom":
            start = cleaned_data.get("date_from")
            end = cleaned_data.get("date_to")
            if start and end:
                if end < start:
                    raise forms.ValidationError("วันที่เริ่มต้องไม่หลังวันที่สิ้นสุด")
                if (end - start).days > MAX_REPORT_DAYS:
                    raise forms.ValidationError("เลือกช่วงวันที่ไม่เกิน 1 ปี")
        return cleaned_data
