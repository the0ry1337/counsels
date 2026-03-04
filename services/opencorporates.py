"""
OpenCorporates client — uses the REST API (with optional API key) as
the primary method, with website HTML scraping as a fallback.

Set the OPENCORPORATES_API_KEY env var for reliable access.
Free API keys are available at https://opencorporates.com/users/sign_up
"""

from __future__ import annotations

import logging
import os
import re

import httpx
from bs4 import BeautifulSoup

from models.company import CompanyInfo, CompanyStatus, KeyPerson

logger = logging.getLogger(__name__)

API_BASE = "https://api.opencorporates.com/v0.4"
WEB_BASE = "https://opencorporates.com"
JURISDICTION = "cn"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _api_key() -> str:
    return os.environ.get("OPENCORPORATES_API_KEY", "")


# ── Public interface ───────────────────────────────────────────────


async def search_company(query: str) -> list[dict]:
    """Search OpenCorporates for Chinese companies matching *query*.

    Tries the REST API first (needs API key), then falls back to HTML scraping.
    """
    key = _api_key()
    if key:
        results = await _api_search(query, key)
        if results:
            return results

    # Fallback: scrape the website HTML
    return await _html_search(query)


async def get_company_details(company_number: str) -> CompanyInfo | None:
    """Fetch detailed info by company number.

    Tries the REST API first, then falls back to HTML scraping.
    """
    key = _api_key()
    if key:
        info = await _api_details(company_number, key)
        if info:
            return info

    return await _html_details(company_number)


# ── REST API methods ───────────────────────────────────────────────


async def _api_search(query: str, api_key: str) -> list[dict]:
    url = f"{API_BASE}/companies/search"
    params = {
        "q": query,
        "jurisdiction_code": JURISDICTION,
        "per_page": 5,
        "api_token": api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logger.warning(
                    "OpenCorporates API search returned %s: %s",
                    resp.status_code,
                    resp.text[:200],
                )
                return []
            data = resp.json()
    except Exception:
        logger.exception("OpenCorporates API search failed")
        return []

    results = []
    for item in data.get("results", {}).get("companies", []):
        c = item.get("company", {})
        results.append({
            "name": c.get("name", ""),
            "company_number": c.get("company_number", ""),
            "jurisdiction": c.get("jurisdiction_code", ""),
            "status": c.get("current_status", ""),
            "incorporation_date": c.get("incorporation_date", ""),
            "address": c.get("registered_address_in_full", ""),
            "opencorporates_url": c.get("opencorporates_url", ""),
        })
    return results


async def _api_details(company_number: str, api_key: str) -> CompanyInfo | None:
    url = f"{API_BASE}/companies/{JURISDICTION}/{company_number}"
    params = {"api_token": api_key}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logger.warning(
                    "OpenCorporates API detail returned %s", resp.status_code
                )
                return None
            data = resp.json()
    except Exception:
        logger.exception("OpenCorporates API detail failed")
        return None

    c = data.get("results", {}).get("company", {})
    if not c:
        return None

    info = CompanyInfo(
        name=c.get("name", ""),
        registration_number=c.get("company_number", ""),
        status=_parse_status(c.get("current_status", "")),
        established_date=c.get("incorporation_date", ""),
        address=c.get("registered_address_in_full", ""),
        company_type=c.get("company_type", ""),
        business_scope=c.get("industry_codes", ""),
        data_source="OpenCorporates API",
    )

    for officer in c.get("officers", []) or []:
        o = officer.get("officer", {})
        info.key_persons.append(KeyPerson(
            name=o.get("name", ""),
            position=o.get("position", ""),
        ))

    return info


# ── HTML scraping fallback ─────────────────────────────────────────


async def _html_search(query: str) -> list[dict]:
    url = f"{WEB_BASE}/companies"
    params = {"q": query, "jurisdiction_code": JURISDICTION, "utf8": "✓"}
    try:
        async with httpx.AsyncClient(
            timeout=15, follow_redirects=True, headers=HEADERS
        ) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logger.warning(
                    "OpenCorporates HTML search returned %s", resp.status_code
                )
                return []
            return _parse_search_page(resp.text)
    except Exception:
        logger.exception("OpenCorporates HTML search failed")
        return []


async def _html_details(company_number: str) -> CompanyInfo | None:
    url = f"{WEB_BASE}/companies/cn/{company_number}"
    try:
        async with httpx.AsyncClient(
            timeout=15, follow_redirects=True, headers=HEADERS
        ) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                logger.warning(
                    "OpenCorporates HTML detail returned %s", resp.status_code
                )
                return None
            return _parse_detail_page(resp.text)
    except Exception:
        logger.exception("OpenCorporates HTML detail failed")
        return None


# ── HTML parsers ───────────────────────────────────────────────────


def _parse_search_page(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    results = []

    for item in soup.select(
        "li.company, li.search-result, ul.companies li, .search_results li"
    ):
        link = item.select_one("a[href*='/companies/cn/']")
        if not link:
            link = item.select_one("a[href*='/companies/']")
        if not link:
            continue

        name = link.get_text(strip=True)
        href = link.get("href", "")
        number_match = re.search(r"/companies/\w+/(.+?)(?:\?|$)", href)
        company_number = number_match.group(1) if number_match else ""

        status_el = item.select_one(
            ".status, .company_status, .current_status, .tag"
        )
        status = status_el.get_text(strip=True) if status_el else ""

        date_el = item.select_one(".incorporation_date, .date")
        inc_date = date_el.get_text(strip=True) if date_el else ""

        results.append({
            "name": name,
            "company_number": company_number,
            "jurisdiction": "cn",
            "status": status,
            "incorporation_date": inc_date,
            "opencorporates_url": (
                f"{WEB_BASE}{href}" if href.startswith("/") else href
            ),
        })

    # Broader fallback selector
    if not results:
        for link in soup.select("a[href*='/companies/']"):
            href = link.get("href", "")
            name = link.get_text(strip=True)
            if not name or len(name) < 2:
                continue
            m = re.search(r"/companies/\w+/(.+?)(?:\?|$)", href)
            if not m:
                continue
            results.append({
                "name": name,
                "company_number": m.group(1),
                "jurisdiction": "cn",
                "status": "",
                "incorporation_date": "",
                "opencorporates_url": (
                    f"{WEB_BASE}{href}" if href.startswith("/") else href
                ),
            })

    return results[:5]


def _parse_detail_page(html: str) -> CompanyInfo | None:
    soup = BeautifulSoup(html, "lxml")

    title_el = soup.select_one("h1.company_name, h1")
    name = title_el.get_text(strip=True) if title_el else ""
    if not name:
        return None

    attrs: dict[str, str] = {}
    for dt in soup.select("dt"):
        key = dt.get_text(strip=True).lower().rstrip(":")
        dd = dt.find_next_sibling("dd")
        if dd:
            attrs[key] = dd.get_text(strip=True)
    for row in soup.select("tr"):
        cells = row.select("td, th")
        if len(cells) >= 2:
            key = cells[0].get_text(strip=True).lower().rstrip(":")
            val = cells[1].get_text(strip=True)
            if val:
                attrs[key] = val

    info = CompanyInfo(
        name=name,
        registration_number=attrs.get(
            "company number",
            attrs.get("registration number", attrs.get("company_number", "")),
        ),
        status=_parse_status(
            attrs.get("status", attrs.get("current status", ""))
        ),
        established_date=attrs.get(
            "incorporation date",
            attrs.get("registered", attrs.get("date established", "")),
        ),
        address=attrs.get(
            "registered address",
            attrs.get("address", attrs.get("registered address in full", "")),
        ),
        company_type=attrs.get("company type", attrs.get("type", "")),
        business_scope=attrs.get(
            "industry codes", attrs.get("business scope", "")
        ),
        data_source="OpenCorporates (web)",
    )

    for officer_el in soup.select(
        ".officers li, #officers li, .officer, .people li"
    ):
        person_link = officer_el.select_one("a")
        person_name = person_link.get_text(strip=True) if person_link else ""
        position = ""
        pos_el = officer_el.select_one(".position, .role")
        if pos_el:
            position = pos_el.get_text(strip=True)
        elif person_name:
            full = officer_el.get_text(strip=True)
            if person_name in full:
                position = full.replace(person_name, "").strip(" -–,")
        if person_name:
            info.key_persons.append(
                KeyPerson(name=person_name, position=position)
            )

    return info


# ── Helpers ────────────────────────────────────────────────────────


def _parse_status(raw: str) -> CompanyStatus:
    s = (raw or "").lower()
    if "active" in s or "存续" in s or "在营" in s:
        return CompanyStatus.ACTIVE
    if "revoke" in s or "吊销" in s:
        return CompanyStatus.REVOKED
    if "cancel" in s or "dissolve" in s or "注销" in s:
        return CompanyStatus.CANCELLED
    return CompanyStatus.UNKNOWN
