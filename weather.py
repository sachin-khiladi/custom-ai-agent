#!/usr/bin/env python3
"""Basic Weather MCP Server using the National Weather Service API."""

from typing import Any
import httpx
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP server
mcp = FastMCP("weather")

# Constants
NWS_API_BASE = "https://api.weather.gov"
USER_AGENT = "weather-app/1.0"


async def make_nws_request(url: str) -> dict[str, Any] | None:
    """Make a request to the NWS API.

    Args:
        url: The URL to request

    Returns:
        JSON response data or None if request fails
    """
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            import logging
            logging.error(f"HTTP error occurred: {e}")
            return None
        except Exception as e:
            import logging
            logging.error(f"Error making request: {e}")
            return None


def format_alert(feature: dict[str, Any]) -> str:
    """Format an alert feature into a readable string.

    Args:
        feature: Alert feature from NWS API

    Returns:
        Formatted alert string
    """
    props = feature.get("properties", {})
    return f"""
Event: {props.get('event', 'Unknown')}
Area: {props.get('areaDesc', 'Unknown')}
Severity: {props.get('severity', 'Unknown')}
Description: {props.get('description', 'No description available')}
Instructions: {props.get('instruction', 'No instructions available')}
""".strip()


@mcp.tool()
async def get_alerts(state: str) -> str:
    """Get weather alerts for a US state.

    Args:
        state: Two-letter US state code (e.g. CA, NY)

    Returns:
        Formatted string of active weather alerts
    """
    state_code = state.upper()
    url = f"{NWS_API_BASE}/alerts/active/area/{state_code}"

    data = await make_nws_request(url)

    if not data or "features" not in data:
        return f"Unable to fetch alerts for {state_code} or no alerts found."

    features = data.get("features", [])
    if not features:
        return f"No active weather alerts for {state_code}."

    alerts = [format_alert(feature) for feature in features]
    return "\n\n---\n\n".join(alerts)


@mcp.tool()
async def get_forecast(latitude: float, longitude: float) -> str:
    """Get weather forecast for a location.

    Args:
        latitude: Latitude of the location (-90 to 90)
        longitude: Longitude of the location (-180 to 180)

    Returns:
        Formatted weather forecast string
    """
    # Get grid point data
    points_url = f"{NWS_API_BASE}/points/{latitude},{longitude}"
    points_data = await make_nws_request(points_url)

    if not points_data:
        return "Unable to fetch forecast data for this location. Make sure coordinates are in the US."

    # Get forecast URL from points data
    properties = points_data.get("properties", {})
    forecast_url = properties.get("forecast")

    if not forecast_url:
        return "Unable to determine forecast URL for this location."

    # Get the actual forecast
    forecast_data = await make_nws_request(forecast_url)

    if not forecast_data:
        return "Unable to fetch detailed forecast."

    # Format the forecast periods
    periods = forecast_data.get("properties", {}).get("periods", [])
    if not periods:
        return "No forecast periods available."

    # Get first 5 periods
    forecasts = []
    for period in periods[:5]:
        forecast = f"""{period.get('name', 'Unknown')}:
Temperature: {period.get('temperature', 'N/A')}°{period.get('temperatureUnit', 'F')}
Wind: {period.get('windSpeed', 'N/A')} {period.get('windDirection', '')}
Forecast: {period.get('detailedForecast', 'No details available')}"""
        forecasts.append(forecast)

    return "\n\n---\n\n".join(forecasts)


def main():
    """Run the MCP server."""
    import logging
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
