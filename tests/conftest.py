"""Pytest configuration and fixtures for weather MCP server tests."""

import pytest


# Note: httpx_mock fixture is provided automatically by pytest-httpx plugin


@pytest.fixture
def sample_alert_feature():
    """Sample alert feature data for testing."""
    return {
        "properties": {
            "event": "Tornado Warning",
            "areaDesc": "San Francisco County",
            "severity": "Extreme",
            "description": "A tornado has been spotted approaching the area.",
            "instruction": "Take shelter immediately in a basement or interior room."
        }
    }


@pytest.fixture
def sample_forecast_period():
    """Sample forecast period data for testing."""
    return {
        "name": "This Afternoon",
        "temperature": 75,
        "temperatureUnit": "F",
        "windSpeed": "10 to 15 mph",
        "windDirection": "SW",
        "shortForecast": "Partly Sunny",
        "detailedForecast": "Partly sunny, with a high near 75. Southwest wind 10 to 15 mph."
    }


@pytest.fixture
def sample_points_response():
    """Sample NWS points API response."""
    return {
        "properties": {
            "forecast": "https://api.weather.gov/gridpoints/MTR/85,105/forecast",
            "forecastHourly": "https://api.weather.gov/gridpoints/MTR/85,105/forecast/hourly",
            "gridId": "MTR",
            "gridX": 85,
            "gridY": 105
        }
    }


@pytest.fixture
def sample_forecast_response():
    """Sample NWS forecast API response."""
    return {
        "properties": {
            "periods": [
                {
                    "name": "This Afternoon",
                    "temperature": 75,
                    "temperatureUnit": "F",
                    "windSpeed": "10 to 15 mph",
                    "windDirection": "SW",
                    "detailedForecast": "Partly sunny, with a high near 75."
                },
                {
                    "name": "Tonight",
                    "temperature": 58,
                    "temperatureUnit": "F",
                    "windSpeed": "5 to 10 mph",
                    "windDirection": "W",
                    "detailedForecast": "Mostly clear, with a low around 58."
                }
            ]
        }
    }


@pytest.fixture
def sample_alerts_response():
    """Sample NWS alerts API response."""
    return {
        "features": [
            {
                "properties": {
                    "event": "Heat Advisory",
                    "areaDesc": "Los Angeles County",
                    "severity": "Moderate",
                    "description": "Dangerously hot conditions with temperatures up to 105 degrees expected.",
                    "instruction": "Drink plenty of fluids, stay in an air-conditioned room, and check on relatives."
                }
            }
        ]
    }
