"""Authentication and RBAC view decorators backed by Django DB sessions."""
from __future__ import annotations

from functools import wraps
from typing import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render

from accounts.models import Employee
from core.exceptions import ServiceError
from core.utils import wants_json

SESSION_EMPLOYEE_ID = "employee_id"


def get_current_employee(request: HttpRequest) -> Employee | None:
    """Resolve the currently signed-in active Employee from Django session."""
    emp_id = request.session.get(SESSION_EMPLOYEE_ID)
    if not emp_id:
        return None
    emp = Employee.objects.active().filter(pk=emp_id).first()
    if emp is None:
        request.session.flush()
        return None
    return emp


def login_employee(request: HttpRequest, employee: Employee) -> None:
    """Persist employee_id into Django DB session with cycle_key to prevent fixation."""
    request.session.cycle_key()
    request.session[SESSION_EMPLOYEE_ID] = employee.id


def logout_employee(request: HttpRequest) -> None:
    """Destroy the current Django session."""
    request.session.flush()


def employee_login_required(view_func: Callable) -> Callable:
    """Require an active signed-in employee; attach `request.employee`."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        emp = get_current_employee(request)
        if emp is None:
            if wants_json(request):
                err = ServiceError("UNAUTHENTICATED")
                return JsonResponse(err.to_dict(), status=err.status)
            return redirect("login")
        request.employee = emp
        return view_func(request, *args, **kwargs)

    return _wrapped


def boss_required(view_func: Callable) -> Callable:
    """Require an active signed-in employee with role == 'boss' (returns 403 otherwise)."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        emp = get_current_employee(request)
        if emp is None:
            if wants_json(request):
                err = ServiceError("UNAUTHENTICATED")
                return JsonResponse(err.to_dict(), status=err.status)
            return redirect("login")
        request.employee = emp
        if not emp.is_boss:
            if wants_json(request):
                err = ServiceError("FORBIDDEN")
                return JsonResponse(err.to_dict(), status=err.status)
            return render(
                request,
                "core/403.html",
                {"employee": emp},
                status=403,
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def anonymous_only(view_func: Callable) -> Callable:
    """Redirect already signed-in employees to the worker page."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if get_current_employee(request) is not None:
            return redirect("worker")
        return view_func(request, *args, **kwargs)

    return _wrapped
