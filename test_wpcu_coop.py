"""
Test suite for WPCU.coop (Western Pacific Credit Union)
Tests connectivity, security, page availability, and HTTP behaviour.
"""

import time
import pytest
import requests
from requests.exceptions import SSLError, ConnectionError, Timeout

BASE_URL = "https://www.wpcu.coop"
HTTP_BASE = "http://www.wpcu.coop"
APEX_HTTP = "http://wpcu.coop"
APEX_HTTPS = "https://wpcu.coop"

TIMEOUT = 15  # seconds


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; WPCU-Test/1.0)"})
    return s


@pytest.fixture(scope="session")
def homepage(session):
    return session.get(BASE_URL, timeout=TIMEOUT)


# ---------------------------------------------------------------------------
# Connectivity & HTTPS
# ---------------------------------------------------------------------------

class TestConnectivity:
    def test_homepage_reachable(self, homepage):
        assert homepage.status_code == 200, (
            f"Homepage returned {homepage.status_code}"
        )

    def test_https_uses_valid_certificate(self):
        """TLS certificate must be valid and trusted."""
        try:
            r = requests.get(BASE_URL, timeout=TIMEOUT, verify=True)
            assert r.status_code < 500
        except SSLError as exc:
            pytest.fail(f"SSL certificate error: {exc}")

    def test_http_redirects_to_https(self, session):
        """Plain HTTP must redirect to HTTPS (301 or 302)."""
        r = session.get(HTTP_BASE, timeout=TIMEOUT, allow_redirects=False)
        assert r.status_code in (301, 302, 307, 308), (
            f"Expected redirect from HTTP, got {r.status_code}"
        )
        location = r.headers.get("Location", "")
        assert location.startswith("https://"), (
            f"Redirect Location is not HTTPS: {location}"
        )

    def test_apex_domain_redirects(self, session):
        """Bare domain (no www) should redirect somewhere valid."""
        r = session.get(APEX_HTTP, timeout=TIMEOUT, allow_redirects=True)
        assert r.status_code == 200, (
            f"Apex domain redirect chain ended with {r.status_code}"
        )

    def test_final_url_is_https(self, homepage):
        assert homepage.url.startswith("https://"), (
            f"Final URL is not HTTPS: {homepage.url}"
        )


# ---------------------------------------------------------------------------
# Response time
# ---------------------------------------------------------------------------

class TestPerformance:
    def test_homepage_loads_within_5_seconds(self, session):
        start = time.time()
        session.get(BASE_URL, timeout=TIMEOUT)
        elapsed = time.time() - start
        assert elapsed < 5, f"Homepage took {elapsed:.2f}s (>5s threshold)"


# ---------------------------------------------------------------------------
# Security headers
# ---------------------------------------------------------------------------

class TestSecurityHeaders:
    def test_strict_transport_security(self, homepage):
        """HSTS header must be present."""
        assert "Strict-Transport-Security" in homepage.headers, (
            "Missing Strict-Transport-Security (HSTS) header"
        )

    def test_hsts_max_age_sufficient(self, homepage):
        """HSTS max-age should be at least 1 year (31536000 seconds)."""
        hsts = homepage.headers.get("Strict-Transport-Security", "")
        for part in hsts.split(";"):
            part = part.strip()
            if part.lower().startswith("max-age="):
                max_age = int(part.split("=", 1)[1].strip())
                assert max_age >= 31536000, (
                    f"HSTS max-age {max_age} is less than one year"
                )
                return
        pytest.fail(f"No max-age directive found in HSTS header: {hsts}")

    def test_x_frame_options(self, homepage):
        """Clickjacking protection header should be present."""
        xfo = homepage.headers.get("X-Frame-Options", "")
        csp = homepage.headers.get("Content-Security-Policy", "")
        assert xfo or "frame-ancestors" in csp.lower(), (
            "Neither X-Frame-Options nor CSP frame-ancestors found"
        )

    def test_x_content_type_options(self, homepage):
        xcto = homepage.headers.get("X-Content-Type-Options", "")
        assert xcto.lower() == "nosniff", (
            f"X-Content-Type-Options should be 'nosniff', got '{xcto}'"
        )

    def test_no_server_version_disclosure(self, homepage):
        """Server header should not expose version details."""
        server = homepage.headers.get("Server", "")
        import re
        assert not re.search(r"\d+\.\d+", server), (
            f"Server header discloses version info: {server}"
        )


# ---------------------------------------------------------------------------
# Key pages
# ---------------------------------------------------------------------------

EXPECTED_PAGES = [
    "/",
    "/about-us",
    "/rates",
    "/contact-us",
    "/loans",
    "/checking",
    "/savings",
]


class TestPageAvailability:
    @pytest.mark.parametrize("path", EXPECTED_PAGES)
    def test_page_returns_200(self, session, path):
        url = BASE_URL + path
        r = session.get(url, timeout=TIMEOUT, allow_redirects=True)
        assert r.status_code == 200, (
            f"GET {url} returned {r.status_code}"
        )

    def test_404_page_works(self, session):
        """Non-existent path should return 404, not a server error."""
        r = session.get(
            BASE_URL + "/this-page-definitely-does-not-exist-xyz123",
            timeout=TIMEOUT,
            allow_redirects=True,
        )
        assert r.status_code == 404, (
            f"Expected 404 for missing page, got {r.status_code}"
        )


# ---------------------------------------------------------------------------
# robots.txt & sitemap
# ---------------------------------------------------------------------------

class TestCrawlability:
    def test_robots_txt_accessible(self, session):
        r = session.get(BASE_URL + "/robots.txt", timeout=TIMEOUT)
        assert r.status_code == 200, (
            f"robots.txt returned {r.status_code}"
        )
        assert "User-agent" in r.text, (
            "robots.txt does not contain a User-agent directive"
        )

    def test_sitemap_accessible(self, session):
        for path in ("/sitemap.xml", "/sitemap_index.xml"):
            r = session.get(BASE_URL + path, timeout=TIMEOUT)
            if r.status_code == 200:
                assert "xml" in r.headers.get("Content-Type", ""), (
                    "Sitemap does not have an XML Content-Type"
                )
                return
        pytest.fail("Neither /sitemap.xml nor /sitemap_index.xml returned 200")


# ---------------------------------------------------------------------------
# Content checks
# ---------------------------------------------------------------------------

class TestContent:
    def test_homepage_contains_brand_name(self, homepage):
        text = homepage.text.lower()
        assert "wpcu" in text or "western pacific credit union" in text, (
            "Homepage does not mention the credit union name"
        )

    def test_homepage_html_doctype(self, homepage):
        assert homepage.text.strip().lower().startswith("<!doctype html"), (
            "Homepage does not start with <!DOCTYPE html>"
        )

    def test_homepage_has_title_tag(self, homepage):
        assert "<title>" in homepage.text.lower(), (
            "Homepage is missing a <title> tag"
        )

    def test_ncua_membership_reference(self, homepage):
        """Credit unions must mention NCUA or federal insurance."""
        text = homepage.text.lower()
        assert "ncua" in text or "federally insured" in text, (
            "Homepage does not reference NCUA or federal deposit insurance"
        )
