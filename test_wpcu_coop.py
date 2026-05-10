"""
HTTP-level tests for WPCU.coop.
Uses: requests, pytest-ads-testplan (ADO test case markers), pytest-azurepipelines.
"""

import re
import time
import pytest
import requests
from requests.exceptions import SSLError

BASE_URL = "https://www.wpcu.coop"
HTTP_BASE = "http://www.wpcu.coop"
APEX_HTTP = "http://wpcu.coop"
TIMEOUT = 15


# ---------------------------------------------------------------------------
# Connectivity & HTTPS
# ---------------------------------------------------------------------------

class TestConnectivity:
    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-001")
    def test_homepage_reachable(self, homepage):
        assert homepage.status_code == 200, (
            f"Homepage returned {homepage.status_code}"
        )

    @pytest.mark.security
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-002")
    def test_https_uses_valid_certificate(self):
        try:
            r = requests.get(BASE_URL, timeout=TIMEOUT, verify=True)
            assert r.status_code < 500
        except SSLError as exc:
            pytest.fail(f"SSL certificate error: {exc}")

    @pytest.mark.security
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-003")
    def test_http_redirects_to_https(self, http_session):
        r = http_session.get(HTTP_BASE, timeout=TIMEOUT, allow_redirects=False)
        assert r.status_code in (301, 302, 307, 308), (
            f"Expected redirect from HTTP, got {r.status_code}"
        )
        location = r.headers.get("Location", "")
        assert location.startswith("https://"), (
            f"Redirect Location is not HTTPS: {location}"
        )

    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-004")
    def test_apex_domain_redirects(self, http_session):
        r = http_session.get(APEX_HTTP, timeout=TIMEOUT, allow_redirects=True)
        assert r.status_code == 200, (
            f"Apex domain redirect chain ended with {r.status_code}"
        )

    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-005")
    def test_final_url_is_https(self, homepage):
        assert homepage.url.startswith("https://"), (
            f"Final URL is not HTTPS: {homepage.url}"
        )


# ---------------------------------------------------------------------------
# Security headers
# ---------------------------------------------------------------------------

class TestSecurityHeaders:
    @pytest.mark.security
    @pytest.mark.test_case_id("TC-010")
    def test_strict_transport_security(self, homepage):
        assert "Strict-Transport-Security" in homepage.headers, (
            "Missing Strict-Transport-Security (HSTS) header"
        )

    @pytest.mark.security
    @pytest.mark.test_case_id("TC-011")
    def test_hsts_max_age_sufficient(self, homepage):
        hsts = homepage.headers.get("Strict-Transport-Security", "")
        for part in hsts.split(";"):
            part = part.strip()
            if part.lower().startswith("max-age="):
                max_age = int(part.split("=", 1)[1].strip())
                assert max_age >= 31536000, (
                    f"HSTS max-age {max_age} is less than one year"
                )
                return
        pytest.fail(f"No max-age directive in HSTS header: {hsts}")

    @pytest.mark.security
    @pytest.mark.test_case_id("TC-012")
    def test_x_frame_options(self, homepage):
        xfo = homepage.headers.get("X-Frame-Options", "")
        csp = homepage.headers.get("Content-Security-Policy", "")
        assert xfo or "frame-ancestors" in csp.lower(), (
            "Neither X-Frame-Options nor CSP frame-ancestors found"
        )

    @pytest.mark.security
    @pytest.mark.test_case_id("TC-013")
    def test_x_content_type_options(self, homepage):
        xcto = homepage.headers.get("X-Content-Type-Options", "")
        assert xcto.lower() == "nosniff", (
            f"X-Content-Type-Options should be 'nosniff', got '{xcto}'"
        )

    @pytest.mark.security
    @pytest.mark.test_case_id("TC-014")
    def test_no_server_version_disclosure(self, homepage):
        server = homepage.headers.get("Server", "")
        assert not re.search(r"\d+\.\d+", server), (
            f"Server header discloses version info: {server}"
        )


# ---------------------------------------------------------------------------
# Page availability
# ---------------------------------------------------------------------------

EXPECTED_PAGES = [
    ("/", "TC-020"),
    ("/about-us", "TC-021"),
    ("/rates", "TC-022"),
    ("/contact-us", "TC-023"),
    ("/loans", "TC-024"),
    ("/checking", "TC-025"),
    ("/savings", "TC-026"),
]


class TestPageAvailability:
    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.parametrize("path,tc_id", EXPECTED_PAGES)
    def test_page_returns_200(self, http_session, path, tc_id, request):
        request.node.add_marker(pytest.mark.test_case_id(tc_id))
        url = BASE_URL + path
        r = http_session.get(url, timeout=TIMEOUT, allow_redirects=True)
        assert r.status_code == 200, f"GET {url} returned {r.status_code}"

    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-027")
    def test_404_page_works(self, http_session):
        r = http_session.get(
            BASE_URL + "/this-page-definitely-does-not-exist-xyz123",
            timeout=TIMEOUT,
            allow_redirects=True,
        )
        assert r.status_code == 404, (
            f"Expected 404 for missing page, got {r.status_code}"
        )


# ---------------------------------------------------------------------------
# Crawlability
# ---------------------------------------------------------------------------

class TestCrawlability:
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-030")
    def test_robots_txt_accessible(self, http_session):
        r = http_session.get(BASE_URL + "/robots.txt", timeout=TIMEOUT)
        assert r.status_code == 200
        assert "User-agent" in r.text

    @pytest.mark.http
    @pytest.mark.test_case_id("TC-031")
    def test_sitemap_accessible(self, http_session):
        for path in ("/sitemap.xml", "/sitemap_index.xml"):
            r = http_session.get(BASE_URL + path, timeout=TIMEOUT)
            if r.status_code == 200:
                assert "xml" in r.headers.get("Content-Type", "")
                return
        pytest.fail("Neither /sitemap.xml nor /sitemap_index.xml returned 200")


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------

class TestContent:
    @pytest.mark.smoke
    @pytest.mark.http
    @pytest.mark.test_case_id("TC-040")
    def test_homepage_contains_brand_name(self, homepage):
        text = homepage.text.lower()
        assert "wpcu" in text or "western pacific credit union" in text

    @pytest.mark.http
    @pytest.mark.test_case_id("TC-041")
    def test_homepage_html_doctype(self, homepage):
        assert homepage.text.strip().lower().startswith("<!doctype html")

    @pytest.mark.http
    @pytest.mark.test_case_id("TC-042")
    def test_homepage_has_title_tag(self, homepage):
        assert "<title>" in homepage.text.lower()

    @pytest.mark.http
    @pytest.mark.test_case_id("TC-043")
    def test_ncua_membership_reference(self, homepage):
        text = homepage.text.lower()
        assert "ncua" in text or "federally insured" in text, (
            "Homepage does not reference NCUA or federal deposit insurance"
        )
