"""Integration tests for the core /health/ endpoint."""
from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse


@pytest.mark.django_db
class TestHealthView:
    def test_health_returns_200_healthy_json(self, client: Client):
        res = client.get(reverse("health"))
        assert res.status_code == 200
        assert res.json() == {"ok": True, "status": "healthy"}
