"""Authentication views: login, register, and logout."""
from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.decorators import anonymous_only, login_employee, logout_employee
from accounts.forms import LoginForm, RegisterForm
from accounts.models import Employee
from accounts.services import AuthService
from core.exceptions import ServiceError
from core.utils import client_ip


@anonymous_only
@require_http_methods(["GET", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    notice_error = ""
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            emp_obj: Employee = form.cleaned_data["employee_id"]
            pin: str = form.cleaned_data["pin"]
            try:
                emp = AuthService().login(emp_obj.id, pin, client_ip=client_ip(request))
            except ServiceError as err:
                if err.code == "EMPLOYEE_NOT_FOUND":
                    form.add_error("employee_id", err.message)
                elif err.code in ("WRONG_PIN", "INVALID_PIN"):
                    form.add_error("pin", err.message)
                else:
                    notice_error = err.message
            else:
                login_employee(request, emp)
                return redirect("worker")
    else:
        form = LoginForm()

    return render(
        request,
        "accounts/login.html",
        {"form": form, "notice_error": notice_error},
    )


@anonymous_only
@require_http_methods(["GET", "POST"])
def register_view(request: HttpRequest) -> HttpResponse:
    notice_error = ""
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            try:
                emp = AuthService().register(
                    name=form.cleaned_data["name"],
                    pin=form.cleaned_data["pin"],
                    pin_confirm=form.cleaned_data["pin_confirm"],
                    client_ip=client_ip(request),
                )
            except ServiceError as err:
                if err.code in ("INVALID_NAME", "NAME_TAKEN"):
                    form.add_error("name", err.message)
                elif err.code == "INVALID_PIN":
                    form.add_error("pin", err.message)
                elif err.code == "PIN_MISMATCH":
                    form.add_error("pin_confirm", err.message)
                else:
                    notice_error = err.message
            else:
                login_employee(request, emp)
                return redirect("worker")
    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form, "notice_error": notice_error},
    )


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout_employee(request)
    return redirect("login")
