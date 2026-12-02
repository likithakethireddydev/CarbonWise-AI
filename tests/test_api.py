"""Tests for FastAPI endpoints."""
import pytest
from unittest.mock import patch


class TestHealthEndpoint:

    def test_health_returns_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "mock_mode" in data


class TestHouseholdAssessment:

    def test_household_assessment_returns_id(self, client):
        import app.config as cfg
        orig = cfg.settings.mock_mode
        cfg.settings.mock_mode = True
        try:
            resp = client.post("/api/v1/assessment/household", json={
                "country": "india",
                "household_size": 4,
                "electricity_kwh": 300,
                "reporting_period": "monthly",
            })
        finally:
            cfg.settings.mock_mode = orig
        assert resp.status_code == 200
        data = resp.json()
        assert "assessment_id" in data

    def test_invalid_household_size(self, client):
        resp = client.post("/api/v1/assessment/household", json={
            "household_size": -1,
            "electricity_kwh": 300,
        })
        assert resp.status_code == 422

    def test_report_retrieved_after_assessment(self, client):
        import app.config as cfg
        orig = cfg.settings.mock_mode
        cfg.settings.mock_mode = True
        try:
            resp = client.post("/api/v1/assessment/household", json={
                "country": "india",
                "household_size": 4,
                "electricity_kwh": 300,
            })
            assert resp.status_code == 200
            aid = resp.json()["assessment_id"]
            report_resp = client.get(f"/api/v1/assessment/{aid}/report")
        finally:
            cfg.settings.mock_mode = orig
        assert report_resp.status_code == 200
        assert report_resp.json()["assessment_id"] == aid


class TestSMEAssessment:

    def test_sme_assessment_returns_id(self, client):
        import app.config as cfg
        orig = cfg.settings.mock_mode
        cfg.settings.mock_mode = True
        try:
            resp = client.post("/api/v1/assessment/sme", json={
                "country": "india",
                "num_employees": 20,
                "electricity_kwh": 2000,
            })
        finally:
            cfg.settings.mock_mode = orig
        assert resp.status_code == 200
        assert "assessment_id" in resp.json()


class TestQuickCalculate:

    def test_quick_calculate_household(self, client):
        resp = client.post("/api/v1/carbon/calculate", json={
            "type": "household",
            "country": "india",
            "household_size": 2,
            "electricity_kwh": 200,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_kg_co2e"] > 0

    def test_quick_calculate_sme(self, client):
        resp = client.post("/api/v1/carbon/calculate", json={
            "type": "sme",
            "country": "india",
            "electricity_kwh": 1000,
        })
        assert resp.status_code == 200


class TestHistory:

    def test_history_returns_list(self, client):
        resp = client.get("/api/v1/assessment/history")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestAgentEndpoints:

    def test_agent_status_404_for_unknown(self, client):
        resp = client.get("/api/v1/agents/status/nonexistent-id")
        assert resp.status_code == 404

    def test_agent_traces_404_for_unknown(self, client):
        resp = client.get("/api/v1/agents/traces/nonexistent-id")
        assert resp.status_code == 404


class TestRecommendations:

    def test_recommendations_404_for_unknown(self, client):
        resp = client.get("/api/v1/recommendations/nonexistent-id")
        assert resp.status_code == 404
