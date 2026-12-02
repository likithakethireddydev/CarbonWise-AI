"""Shared pytest fixtures."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


@pytest.fixture
def sample_household_data():
    return {
        "country": "india",
        "household_size": 4,
        "electricity_kwh": 300.0,
        "lpg_kg": 10.0,
        "petrol_car_km": 500.0,
        "reporting_period": "monthly",
    }


@pytest.fixture
def sample_sme_data():
    return {
        "country": "india",
        "num_employees": 20,
        "electricity_kwh": 2000.0,
        "diesel_litres": 100.0,
        "reporting_period": "monthly",
    }


@pytest.fixture
def mock_llm_response():
    mock = MagicMock()
    mock.content = (
        '[{"id":"r1","title":"Switch to LED lighting","description":"Replace bulbs","'
        'category":"electricity","estimated_reduction_pct":"20-30%","cost":"low",'
        '"difficulty":"easy","implementation_steps":["Step 1","Step 2"],'
        '"sources":["https://beeindia.gov.in"],"reason":"High electricity hotspot",'
        '"limitations":"Requires upfront investment"}]'
    )
    return mock
