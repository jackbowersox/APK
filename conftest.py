import pytest
import requests

BASE_URL = "https://www.wpcu.coop"
TIMEOUT = 15


@pytest.fixture(scope="session")
def http_session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; WPCU-Test/1.0)"})
    return s


@pytest.fixture(scope="session")
def homepage(http_session):
    return http_session.get(BASE_URL, timeout=TIMEOUT)


# Playwright browser defaults (used by pytest-playwright)
@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "ignore_https_errors": False,
        "record_har_path": "results/wpcu.har",
    }
