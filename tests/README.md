# Weather MCP Server Test Suite

Comprehensive unit tests for the Weather MCP Server using industry-standard testing tools.

## Testing Stack

- **pytest** (v8.0+): Industry-standard Python testing framework
- **pytest-asyncio** (v0.24+): Support for testing async functions
- **pytest-cov** (v6.0+): Code coverage measurement and reporting
- **pytest-httpx** (v0.35+): Mocking HTTP requests for testing
- **pytest-mock** (v3.14+): Enhanced mocking capabilities

## Test Coverage

Current code coverage: **95%**

The test suite covers:
- ✅ All async API request functions
- ✅ Alert formatting logic
- ✅ Weather alerts retrieval
- ✅ Weather forecast retrieval
- ✅ Error handling scenarios
- ✅ Edge cases and boundary conditions

## Running Tests

### Install Dependencies

```bash
# Install all dev dependencies including test tools
uv sync --extra dev
```

### Run All Tests

```bash
# Run all tests with coverage report
uv run pytest

# Run without coverage
uv run pytest --no-cov
```

### Run Specific Tests

```bash
# Run a specific test class
uv run pytest tests/test_weather.py::TestMakeNWSRequest

# Run a specific test method
uv run pytest tests/test_weather.py::TestMakeNWSRequest::test_successful_request

# Run tests matching a pattern
uv run pytest -k "alert"
```

### Coverage Reports

```bash
# Generate HTML coverage report
uv run pytest --cov=. --cov-report=html

# View coverage in terminal
uv run pytest --cov=. --cov-report=term-missing

# Generate XML coverage report (for CI/CD)
uv run pytest --cov=. --cov-report=xml
```

The HTML coverage report is generated in the `htmlcov/` directory. Open `htmlcov/index.html` in your browser to view detailed coverage.

### Verbose Output

```bash
# Run with verbose output
uv run pytest -v

# Run with very verbose output (shows test details)
uv run pytest -vv
```

## Test Structure

```
tests/
├── __init__.py           # Package marker
├── conftest.py          # Pytest fixtures and configuration
├── test_weather.py      # Main test suite
└── README.md           # This file
```

## Test Categories

### 1. TestMakeNWSRequest
Tests for the HTTP request utility function:
- Successful API requests
- HTTP errors (404, 500, etc.)
- Timeout handling
- Network errors
- JSON decode errors

### 2. TestFormatAlert
Tests for alert formatting:
- Complete alert data
- Missing properties
- Partial data
- Empty strings

### 3. TestGetAlerts
Tests for the get_alerts MCP tool:
- Successful alert retrieval (single and multiple alerts)
- No active alerts
- State code normalization (lowercase to uppercase)
- API errors
- Network timeouts
- Missing data fields

### 4. TestGetForecast
Tests for the get_forecast MCP tool:
- Successful forecast retrieval
- Multi-step API calls (points → forecast)
- Limiting to 5 forecast periods
- API errors at each step
- Missing forecast URLs
- Missing forecast periods
- Missing period fields
- Network errors

### 5. TestEdgeCases
Edge cases and boundary conditions:
- Single alert (no separator)
- Extreme coordinates
- Boundary values

## Continuous Integration

The test suite is configured to:
- Fail if coverage drops below 80% (`--cov-fail-under=80`)
- Generate multiple report formats (terminal, HTML, XML)
- Run automatically on every commit (recommended)

## Mocking Strategy

Tests use `pytest-httpx` to mock HTTP requests:
- No real API calls are made during testing
- Predictable, fast, and reliable tests
- Complete control over API responses
- Easy to test error conditions

## Adding New Tests

When adding new functionality:

1. Write tests for the new code in [test_weather.py](test_weather.py)
2. Follow the existing test structure and naming conventions
3. Use fixtures from [conftest.py](conftest.py) for common test data
4. Ensure tests are async if testing async functions
5. Run tests and verify coverage remains above 80%

Example:
```python
@pytest.mark.asyncio
async def test_new_feature(httpx_mock):
    """Test description."""
    # Arrange: Set up test data and mocks
    httpx_mock.add_response(url="...", json={...})

    # Act: Call the function
    result = await new_feature()

    # Assert: Verify the result
    assert result == expected_value
```

## Troubleshooting

### Tests fail with import errors
```bash
# Reinstall dependencies
uv sync --extra dev
```

### Coverage is too low
```bash
# Generate HTML report to see what's not covered
uv run pytest --cov=. --cov-report=html
# Open htmlcov/index.html to see uncovered lines
```

### Async test errors
Make sure async tests are marked with `@pytest.mark.asyncio` decorator.

## Resources

- [pytest documentation](https://docs.pytest.org/)
- [pytest-asyncio documentation](https://pytest-asyncio.readthedocs.io/)
- [pytest-httpx documentation](https://colin-b.github.io/pytest_httpx/)
- [Coverage.py documentation](https://coverage.readthedocs.io/)
