"""Comprehensive unit tests for the weather MCP server."""

import pytest
import httpx
from unittest.mock import AsyncMock, Mock, patch
from weather import (
    make_nws_request,
    format_alert,
    get_alerts,
    get_forecast,
    NWS_API_BASE,
    USER_AGENT,
)


class TestMakeNWSRequest:
    """Tests for the make_nws_request function."""

    @pytest.mark.asyncio
    async def test_successful_request(self, httpx_mock):
        """Test successful API request returns JSON data."""
        url = f"{NWS_API_BASE}/test"
        expected_data = {"test": "data", "status": "success"}

        httpx_mock.add_response(
            url=url,
            json=expected_data,
            status_code=200
        )

        result = await make_nws_request(url)

        assert result == expected_data

        # Verify headers were set correctly
        request = httpx_mock.get_request()
        assert request.headers["User-Agent"] == USER_AGENT
        assert request.headers["Accept"] == "application/geo+json"

    @pytest.mark.asyncio
    async def test_http_error(self, httpx_mock):
        """Test HTTP error returns None."""
        url = f"{NWS_API_BASE}/test"

        httpx_mock.add_response(
            url=url,
            status_code=404
        )

        result = await make_nws_request(url)

        assert result is None

    @pytest.mark.asyncio
    async def test_timeout_error(self, httpx_mock):
        """Test timeout error returns None."""
        url = f"{NWS_API_BASE}/test"

        httpx_mock.add_exception(httpx.TimeoutException("Timeout"))

        result = await make_nws_request(url)

        assert result is None

    @pytest.mark.asyncio
    async def test_network_error(self, httpx_mock):
        """Test network error returns None."""
        url = f"{NWS_API_BASE}/test"

        httpx_mock.add_exception(httpx.ConnectError("Connection failed"))

        result = await make_nws_request(url)

        assert result is None

    @pytest.mark.asyncio
    async def test_json_decode_error(self, httpx_mock):
        """Test JSON decode error returns None."""
        url = f"{NWS_API_BASE}/test"

        httpx_mock.add_response(
            url=url,
            content=b"invalid json",
            status_code=200
        )

        result = await make_nws_request(url)

        assert result is None

    @pytest.mark.asyncio
    async def test_server_error(self, httpx_mock):
        """Test server error (500) returns None."""
        url = f"{NWS_API_BASE}/test"

        httpx_mock.add_response(
            url=url,
            status_code=500
        )

        result = await make_nws_request(url)

        assert result is None


class TestFormatAlert:
    """Tests for the format_alert function."""

    def test_format_alert_complete_data(self):
        """Test formatting alert with all fields present."""
        feature = {
            "properties": {
                "event": "Tornado Warning",
                "areaDesc": "San Francisco County",
                "severity": "Extreme",
                "description": "A tornado has been spotted",
                "instruction": "Take shelter immediately"
            }
        }

        result = format_alert(feature)

        assert "Event: Tornado Warning" in result
        assert "Area: San Francisco County" in result
        assert "Severity: Extreme" in result
        assert "Description: A tornado has been spotted" in result
        assert "Instructions: Take shelter immediately" in result

    def test_format_alert_missing_properties(self):
        """Test formatting alert with missing properties object."""
        feature = {}

        result = format_alert(feature)

        assert "Event: Unknown" in result
        assert "Area: Unknown" in result
        assert "Severity: Unknown" in result
        assert "Description: No description available" in result
        assert "Instructions: No instructions available" in result

    def test_format_alert_partial_data(self):
        """Test formatting alert with some missing fields."""
        feature = {
            "properties": {
                "event": "Flood Warning",
                "areaDesc": "Los Angeles County"
            }
        }

        result = format_alert(feature)

        assert "Event: Flood Warning" in result
        assert "Area: Los Angeles County" in result
        assert "Severity: Unknown" in result
        assert "Description: No description available" in result
        assert "Instructions: No instructions available" in result

    def test_format_alert_empty_strings(self):
        """Test formatting alert with empty string values."""
        feature = {
            "properties": {
                "event": "",
                "areaDesc": "",
                "severity": "",
                "description": "",
                "instruction": ""
            }
        }

        result = format_alert(feature)

        # Empty strings should still be used (not fall back to Unknown)
        assert "Event:" in result
        assert "Area:" in result


class TestGetAlerts:
    """Tests for the get_alerts MCP tool."""

    @pytest.mark.asyncio
    async def test_get_alerts_success_with_alerts(self, httpx_mock):
        """Test getting alerts when alerts are present."""
        state = "CA"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        mock_data = {
            "features": [
                {
                    "properties": {
                        "event": "Heat Advisory",
                        "areaDesc": "Los Angeles County",
                        "severity": "Moderate",
                        "description": "Temperatures above 100F",
                        "instruction": "Stay hydrated"
                    }
                },
                {
                    "properties": {
                        "event": "Wind Warning",
                        "areaDesc": "San Diego County",
                        "severity": "Severe",
                        "description": "Winds up to 60 mph",
                        "instruction": "Secure loose objects"
                    }
                }
            ]
        }

        httpx_mock.add_response(
            url=url,
            json=mock_data,
            status_code=200
        )

        result = await get_alerts(state)

        assert "Heat Advisory" in result
        assert "Wind Warning" in result
        assert "Los Angeles County" in result
        assert "San Diego County" in result
        assert "---" in result  # Separator between alerts

    @pytest.mark.asyncio
    async def test_get_alerts_no_alerts(self, httpx_mock):
        """Test getting alerts when no alerts are present."""
        state = "CA"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        mock_data = {"features": []}

        httpx_mock.add_response(
            url=url,
            json=mock_data,
            status_code=200
        )

        result = await get_alerts(state)

        assert "No active weather alerts for CA" in result

    @pytest.mark.asyncio
    async def test_get_alerts_lowercase_state(self, httpx_mock):
        """Test that lowercase state code is converted to uppercase."""
        state = "ca"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        mock_data = {"features": []}

        httpx_mock.add_response(
            url=url,
            json=mock_data,
            status_code=200
        )

        result = await get_alerts(state)

        assert "CA" in result
        # Verify the URL was called with uppercase
        request = httpx_mock.get_request()
        assert "/CA" in str(request.url)

    @pytest.mark.asyncio
    async def test_get_alerts_api_error(self, httpx_mock):
        """Test handling of API errors."""
        state = "CA"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        httpx_mock.add_response(
            url=url,
            status_code=500
        )

        result = await get_alerts(state)

        assert "Unable to fetch alerts" in result

    @pytest.mark.asyncio
    async def test_get_alerts_no_features_key(self, httpx_mock):
        """Test handling of response without features key."""
        state = "CA"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        mock_data = {"status": "ok"}

        httpx_mock.add_response(
            url=url,
            json=mock_data,
            status_code=200
        )

        result = await get_alerts(state)

        assert "Unable to fetch alerts" in result

    @pytest.mark.asyncio
    async def test_get_alerts_network_timeout(self, httpx_mock):
        """Test handling of network timeout."""
        state = "CA"
        url = f"{NWS_API_BASE}/alerts/active/area/CA"

        httpx_mock.add_exception(httpx.TimeoutException("Timeout"))

        result = await get_alerts(state)

        assert "Unable to fetch alerts" in result


class TestGetForecast:
    """Tests for the get_forecast MCP tool."""

    @pytest.mark.asyncio
    async def test_get_forecast_success(self, httpx_mock):
        """Test successful forecast retrieval."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/MTR/85,105/forecast"

        # Mock points endpoint
        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        # Mock forecast endpoint
        forecast_data = {
            "properties": {
                "periods": [
                    {
                        "name": "Today",
                        "temperature": 72,
                        "temperatureUnit": "F",
                        "windSpeed": "10 mph",
                        "windDirection": "NW",
                        "detailedForecast": "Sunny and pleasant"
                    },
                    {
                        "name": "Tonight",
                        "temperature": 55,
                        "temperatureUnit": "F",
                        "windSpeed": "5 mph",
                        "windDirection": "W",
                        "detailedForecast": "Clear skies"
                    }
                ]
            }
        }

        httpx_mock.add_response(
            url=forecast_url,
            json=forecast_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        assert "Today" in result
        assert "Tonight" in result
        assert "72°F" in result
        assert "55°F" in result
        assert "Sunny and pleasant" in result
        assert "Clear skies" in result
        assert "---" in result  # Separator

    @pytest.mark.asyncio
    async def test_get_forecast_limits_to_five_periods(self, httpx_mock):
        """Test that forecast is limited to first 5 periods."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/MTR/85,105/forecast"

        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        # Create 10 periods
        periods = [
            {
                "name": f"Period {i}",
                "temperature": 70 + i,
                "temperatureUnit": "F",
                "windSpeed": "10 mph",
                "windDirection": "N",
                "detailedForecast": f"Forecast for period {i}"
            }
            for i in range(10)
        ]

        forecast_data = {"properties": {"periods": periods}}

        httpx_mock.add_response(
            url=forecast_url,
            json=forecast_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        # Should contain first 5 periods
        for i in range(5):
            assert f"Period {i}" in result

        # Should not contain periods 5-9
        for i in range(5, 10):
            assert f"Period {i}" not in result

    @pytest.mark.asyncio
    async def test_get_forecast_points_api_error(self, httpx_mock):
        """Test handling of points API error."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"

        httpx_mock.add_response(
            url=points_url,
            status_code=404
        )

        result = await get_forecast(lat, lon)

        assert "Unable to fetch forecast data" in result
        assert "Make sure coordinates are in the US" in result

    @pytest.mark.asyncio
    async def test_get_forecast_no_forecast_url(self, httpx_mock):
        """Test handling when points response doesn't contain forecast URL."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"

        points_data = {"properties": {}}

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        assert "Unable to determine forecast URL" in result

    @pytest.mark.asyncio
    async def test_get_forecast_api_error(self, httpx_mock):
        """Test handling of forecast API error."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/MTR/85,105/forecast"

        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        httpx_mock.add_response(
            url=forecast_url,
            status_code=500
        )

        result = await get_forecast(lat, lon)

        assert "Unable to fetch detailed forecast" in result

    @pytest.mark.asyncio
    async def test_get_forecast_no_periods(self, httpx_mock):
        """Test handling when forecast response has no periods."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/MTR/85,105/forecast"

        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        forecast_data = {"properties": {"periods": []}}

        httpx_mock.add_response(
            url=forecast_url,
            json=forecast_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        assert "No forecast periods available" in result

    @pytest.mark.asyncio
    async def test_get_forecast_missing_period_fields(self, httpx_mock):
        """Test handling of periods with missing fields."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/MTR/85,105/forecast"

        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        # Period with missing fields
        forecast_data = {
            "properties": {
                "periods": [
                    {
                        "name": "Today"
                        # Missing temperature, wind, etc.
                    }
                ]
            }
        }

        httpx_mock.add_response(
            url=forecast_url,
            json=forecast_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        assert "Today" in result
        assert "N/A" in result  # Should have N/A for missing fields

    @pytest.mark.asyncio
    async def test_get_forecast_network_error(self, httpx_mock):
        """Test handling of network errors."""
        lat, lon = 37.7749, -122.4194
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"

        httpx_mock.add_exception(httpx.ConnectError("Connection failed"))

        result = await get_forecast(lat, lon)

        assert "Unable to fetch forecast data" in result


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_get_alerts_single_alert(self, httpx_mock):
        """Test getting a single alert (no separator needed)."""
        url = f"{NWS_API_BASE}/alerts/active/area/TX"

        mock_data = {
            "features": [
                {
                    "properties": {
                        "event": "Heat Advisory",
                        "areaDesc": "Dallas County",
                        "severity": "Moderate",
                        "description": "Hot weather",
                        "instruction": "Stay cool"
                    }
                }
            ]
        }

        httpx_mock.add_response(
            url=url,
            json=mock_data,
            status_code=200
        )

        result = await get_alerts("TX")

        assert "Heat Advisory" in result
        # Should not have separator for single alert
        separator_count = result.count("---")
        assert separator_count == 0

    @pytest.mark.asyncio
    async def test_extreme_coordinates(self, httpx_mock):
        """Test forecast with boundary coordinate values."""
        # Test with extreme but valid US coordinates
        lat, lon = 71.2906, -156.7886  # Alaska
        points_url = f"{NWS_API_BASE}/points/{lat},{lon}"
        forecast_url = "https://api.weather.gov/gridpoints/AFC/1,1/forecast"

        points_data = {
            "properties": {
                "forecast": forecast_url
            }
        }

        httpx_mock.add_response(
            url=points_url,
            json=points_data,
            status_code=200
        )

        forecast_data = {
            "properties": {
                "periods": [
                    {
                        "name": "Today",
                        "temperature": -10,
                        "temperatureUnit": "F",
                        "windSpeed": "50 mph",
                        "windDirection": "N",
                        "detailedForecast": "Very cold"
                    }
                ]
            }
        }

        httpx_mock.add_response(
            url=forecast_url,
            json=forecast_data,
            status_code=200
        )

        result = await get_forecast(lat, lon)

        assert "-10°F" in result
        assert "Very cold" in result
