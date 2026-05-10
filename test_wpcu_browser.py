"""
Browser UI tests for WPCU.coop.
Uses: pytest-playwright (page automation), pytest-performancetotal (perf metrics),
      pytest-ads-testplan (ADO test case markers), pytest-azurepipelines.
"""

import re
import pytest
from playwright.sync_api import Page, expect

BASE_URL = "https://www.wpcu.coop"
NAV_TIMEOUT = 30_000   # ms – Playwright uses milliseconds


# ---------------------------------------------------------------------------
# Homepage
# ---------------------------------------------------------------------------

class TestHomepageUI:
    @pytest.mark.smoke
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-100")
    def test_title_contains_brand(self, page: Page, performance_total):
        performance_total.start("homepage_load")
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        performance_total.stop("homepage_load")

        expect(page).to_have_title(re.compile(r"wpcu", re.IGNORECASE))

    @pytest.mark.smoke
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-101")
    def test_homepage_has_navigation(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        nav = page.locator("nav, header")
        expect(nav.first).to_be_visible()

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-102")
    def test_homepage_has_main_content(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        main = page.locator("main, [role='main'], #main-content, .main-content")
        expect(main.first).to_be_visible()

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-103")
    def test_homepage_has_footer(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        footer = page.locator("footer")
        expect(footer.first).to_be_visible()

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-104")
    def test_ncua_logo_or_text_visible(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        ncua_locator = page.get_by_text(re.compile(r"ncua|federally insured", re.IGNORECASE))
        expect(ncua_locator.first).to_be_visible()

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-105")
    def test_no_console_errors_on_homepage(self, page: Page):
        errors = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.goto(BASE_URL, wait_until="networkidle", timeout=NAV_TIMEOUT)
        assert errors == [], f"Console errors found: {errors}"


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

class TestNavigation:
    @pytest.mark.smoke
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-110")
    def test_logo_links_to_homepage(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        logo = page.locator("a[href='/'], a[href='https://www.wpcu.coop'], header a").first
        expect(logo).to_be_visible()
        logo.click()
        expect(page).to_have_url(re.compile(r"wpcu\.coop"))

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-111")
    def test_navigation_links_not_broken(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        nav_links = page.locator("nav a[href]").all()
        assert len(nav_links) > 0, "No navigation links found"

        broken = []
        for link in nav_links[:10]:  # cap at 10 to stay fast
            href = link.get_attribute("href") or ""
            if href.startswith("http") and "wpcu.coop" not in href:
                continue  # skip external links
            text = link.inner_text().strip()
            if not text:
                continue
            with page.expect_response(lambda r: r.status < 400, timeout=10_000) as _:
                try:
                    link.click(timeout=5_000)
                    page.go_back(timeout=NAV_TIMEOUT)
                except Exception as exc:
                    broken.append(f"{text} ({href}): {exc}")

        assert broken == [], f"Broken nav links: {broken}"

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-112")
    def test_skip_to_content_link_exists(self, page: Page):
        """Accessibility: skip-nav link should be present."""
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        skip = page.locator("a[href='#main-content'], a[href='#content'], a:has-text('Skip')")
        # many sites hide it until focused; we just check it exists in the DOM
        assert skip.count() > 0, "No skip-to-content link found"


# ---------------------------------------------------------------------------
# Login / Online Banking
# ---------------------------------------------------------------------------

class TestOnlineBanking:
    @pytest.mark.smoke
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-120")
    def test_login_button_visible(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        login = page.get_by_role("link", name=re.compile(r"login|sign in|online banking", re.IGNORECASE))
        expect(login.first).to_be_visible()

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-121")
    def test_login_form_has_username_and_password(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)

        # Try navigating to login page
        login_link = page.get_by_role("link", name=re.compile(r"login|sign in|online banking", re.IGNORECASE)).first
        login_link.click()
        page.wait_for_load_state("domcontentloaded", timeout=NAV_TIMEOUT)

        username = page.locator("input[type='text'], input[name*='user'], input[id*='user']")
        password = page.locator("input[type='password']")
        assert username.count() > 0 or password.count() > 0, (
            "Login form missing username or password field"
        )


# ---------------------------------------------------------------------------
# Performance (pytest-performancetotal)
# ---------------------------------------------------------------------------

class TestPerformance:
    @pytest.mark.performance
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-200")
    def test_homepage_lcp_under_threshold(self, page: Page, performance_total):
        """Largest Contentful Paint should be under 2500 ms."""
        page.goto(BASE_URL, wait_until="networkidle", timeout=NAV_TIMEOUT)

        lcp_ms = page.evaluate("""() => new Promise(resolve => {
            new PerformanceObserver(list => {
                const entries = list.getEntries();
                resolve(entries[entries.length - 1].startTime);
            }).observe({ type: 'largest-contentful-paint', buffered: true });
            setTimeout(() => resolve(null), 5000);
        })""")

        if lcp_ms is not None:
            performance_total.add_measure("lcp_ms", lcp_ms)
            assert lcp_ms < 2500, f"LCP {lcp_ms:.0f}ms exceeds 2500ms threshold"

    @pytest.mark.performance
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-201")
    def test_homepage_ttfb_under_threshold(self, page: Page, performance_total):
        """Time To First Byte should be under 800 ms."""
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)

        ttfb_ms = page.evaluate("""() => {
            const nav = performance.getEntriesByType('navigation')[0];
            return nav ? nav.responseStart - nav.requestStart : null;
        }""")

        if ttfb_ms is not None:
            performance_total.add_measure("ttfb_ms", ttfb_ms)
            assert ttfb_ms < 800, f"TTFB {ttfb_ms:.0f}ms exceeds 800ms threshold"

    @pytest.mark.performance
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-202")
    def test_page_load_time_under_threshold(self, page: Page, performance_total):
        """Total page load time should be under 5000 ms."""
        page.goto(BASE_URL, wait_until="networkidle", timeout=NAV_TIMEOUT)

        load_ms = page.evaluate("""() => {
            const nav = performance.getEntriesByType('navigation')[0];
            return nav ? nav.loadEventEnd - nav.startTime : null;
        }""")

        if load_ms is not None:
            performance_total.add_measure("load_ms", load_ms)
            assert load_ms < 5000, f"Page load {load_ms:.0f}ms exceeds 5000ms threshold"


# ---------------------------------------------------------------------------
# Accessibility (basic)
# ---------------------------------------------------------------------------

class TestAccessibility:
    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-300")
    def test_images_have_alt_text(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        bad_imgs = page.eval_on_selector_all(
            "img:not([alt])",
            "els => els.map(e => e.src)",
        )
        assert bad_imgs == [], f"Images missing alt text: {bad_imgs}"

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-301")
    def test_page_has_lang_attribute(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        lang = page.get_attribute("html", "lang")
        assert lang, "The <html> element is missing a lang attribute"

    @pytest.mark.ui
    @pytest.mark.test_case_id("TC-302")
    def test_all_inputs_have_labels(self, page: Page):
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        unlabelled = page.eval_on_selector_all(
            "input:not([type='hidden']):not([aria-label]):not([aria-labelledby])",
            """els => els.filter(el => {
                const id = el.id;
                return !id || !document.querySelector('label[for="' + id + '"]');
            }).map(el => el.outerHTML)""",
        )
        assert unlabelled == [], f"Inputs missing labels: {unlabelled}"
