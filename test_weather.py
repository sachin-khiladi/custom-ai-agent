#!/usr/bin/env python3
"""Simple test script for the weather MCP server."""

import asyncio
import httpx


async def test_nws_api():
    """Test that we can reach the NWS API."""
    print("Testing National Weather Service API connection...")

    # Test alerts endpoint
    print("\n1. Testing alerts for California (CA)...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.weather.gov/alerts/active/area/CA",
                headers={
                    "User-Agent": "weather-app/1.0",
                    "Accept": "application/geo+json"
                },
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            features = data.get("features", [])
            print(f"   ✓ Successfully fetched alerts. Found {len(features)} active alerts.")
    except Exception as e:
        print(f"   ✗ Error: {e}")

    # Test forecast endpoint
    print("\n2. Testing forecast for San Francisco (37.7749, -122.4194)...")
    try:
        async with httpx.AsyncClient() as client:
            # First get grid point
            response = await client.get(
                "https://api.weather.gov/points/37.7749,-122.4194",
                headers={
                    "User-Agent": "weather-app/1.0",
                    "Accept": "application/geo+json"
                },
                timeout=30.0
            )
            response.raise_for_status()
            points_data = response.json()
            forecast_url = points_data["properties"]["forecast"]
            print(f"   ✓ Got grid point. Forecast URL: {forecast_url}")

            # Get forecast
            response = await client.get(
                forecast_url,
                headers={
                    "User-Agent": "weather-app/1.0",
                    "Accept": "application/geo+json"
                },
                timeout=30.0
            )
            response.raise_for_status()
            forecast_data = response.json()
            periods = forecast_data["properties"]["periods"]
            print(f"   ✓ Successfully fetched forecast. Got {len(periods)} periods.")

            # Show first period
            if periods:
                first = periods[0]
                print(f"\n   Current forecast:")
                print(f"   {first['name']}: {first['temperature']}°{first['temperatureUnit']}")
                print(f"   {first['shortForecast']}")
    except Exception as e:
        print(f"   ✗ Error: {e}")

    print("\n" + "="*60)
    print("API connectivity test complete!")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(test_nws_api())
