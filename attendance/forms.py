"""Django Form for clock-in/out submission."""
from __future__ import annotations

from django import forms

from attendance.models import Attendance


class ClockForm(forms.Form):
    type = forms.ChoiceField(
        choices=Attendance.EventType.choices,
        error_messages={
            "required": "ระบุประเภทการบันทึกเวลา",
            "invalid_choice": "type ต้องเป็น in หรือ out",
        },
    )
    photo = forms.FileField(
        error_messages={"required": "ต้องถ่ายรูปก่อน จึงจะบันทึกเวลาได้"},
    )
