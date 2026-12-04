"""Django Forms for employee login and registration."""
from __future__ import annotations

from django import forms

from accounts.models import Employee
from accounts.services import PIN_PATTERN, clean_name


class LoginForm(forms.Form):
    employee_id = forms.ModelChoiceField(
        queryset=Employee.objects.active().order_by("name", "id"),
        empty_label="— เลือกชื่อของคุณ —",
        label="ชื่อพนักงาน",
        error_messages={
            "required": "เลือกชื่อพนักงานก่อนเข้าสู่ระบบ",
            "invalid_choice": "ไม่พบชื่อนี้ในรายชื่อพนักงาน เลือกชื่อใหม่อีกครั้ง",
        },
        widget=forms.Select(attrs={"id": "employee", "autocomplete": "username"}),
    )
    pin = forms.CharField(
        min_length=6,
        max_length=6,
        label="PIN 6 หลัก",
        error_messages={
            "required": "ใส่ PIN เป็นตัวเลข 6 หลัก",
            "min_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
            "max_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
        },
        widget=forms.PasswordInput(
            attrs={
                "id": "pin",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "maxlength": "6",
                "autocomplete": "current-password",
                "placeholder": "••••••",
            }
        ),
    )

    def clean_pin(self) -> str:
        pin = (self.cleaned_data.get("pin") or "").strip()
        if not PIN_PATTERN.fullmatch(pin):
            raise forms.ValidationError("ใส่ PIN เป็นตัวเลข 6 หลัก")
        return pin


class RegisterForm(forms.Form):
    name = forms.CharField(
        max_length=80,
        label="ชื่อ-นามสกุล",
        error_messages={
            "required": "ใส่ชื่อ-นามสกุลของคุณ",
            "max_length": "ชื่อยาวเกิน 80 ตัวอักษร",
        },
        widget=forms.TextInput(
            attrs={
                "id": "name",
                "maxlength": "80",
                "autocomplete": "name",
                "placeholder": "เช่น สมชาย ใจดี",
            }
        ),
    )
    pin = forms.CharField(
        min_length=6,
        max_length=6,
        label="ตั้ง PIN 6 หลัก",
        error_messages={
            "required": "ใส่ PIN เป็นตัวเลข 6 หลัก",
            "min_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
            "max_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
        },
        widget=forms.PasswordInput(
            attrs={
                "id": "pin",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "maxlength": "6",
                "autocomplete": "new-password",
                "placeholder": "ตัวเลข 6 หลัก",
            }
        ),
    )
    pin_confirm = forms.CharField(
        min_length=6,
        max_length=6,
        label="ยืนยัน PIN อีกครั้ง",
        error_messages={
            "required": "ใส่ PIN ยืนยันอีกครั้ง",
            "min_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
            "max_length": "ใส่ PIN เป็นตัวเลข 6 หลัก",
        },
        widget=forms.PasswordInput(
            attrs={
                "id": "pin-confirm",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "maxlength": "6",
                "autocomplete": "new-password",
                "placeholder": "ใส่ PIN เดิมอีกครั้ง",
            }
        ),
    )

    def clean_name(self) -> str:
        cleaned = clean_name(self.cleaned_data.get("name"))
        if not cleaned or len(cleaned) > 80:
            raise forms.ValidationError("ใส่ชื่อ-นามสกุลของคุณ")
        return cleaned

    def clean_pin(self) -> str:
        pin = (self.cleaned_data.get("pin") or "").strip()
        if not PIN_PATTERN.fullmatch(pin):
            raise forms.ValidationError("ใส่ PIN เป็นตัวเลข 6 หลัก")
        return pin

    def clean(self) -> dict:
        cleaned_data = super().clean()
        pin = cleaned_data.get("pin")
        pin_confirm = (cleaned_data.get("pin_confirm") or "").strip()
        if pin and pin_confirm and pin != pin_confirm:
            self.add_error("pin_confirm", "PIN 2 ช่องไม่ตรงกัน ใส่อีกครั้ง")
        return cleaned_data
