"""
Scraper for the National Enterprise Credit Information Publicity System (GSXT).

GSXT (国家企业信用信息公示系统) uses heavy anti-bot protections (CAPTCHA, etc.).
This module provides a best-effort scraper that works for simple queries.
If GSXT blocks the request, the bot falls back to other data sources.
"""

from __future__ import annotations

import logging
import re

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

from models.company import (
    CompanyInfo,
    CompanyStatus,
    KeyPerson,
    Shareholder,
)

GSXT_SEARCH_URL = "https://www.gsxt.gov.cn/corp-query-search-1.html"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


async def search_gsxt(query: str) -> list[dict]:
    """
    Attempt to search GSXT.  Returns a list of basic company dicts.
    May return an empty list if GSXT blocks the request (CAPTCHA, rate-limit).
    """
    try:
        async with httpx.AsyncClient(
            timeout=10, follow_redirects=True, headers=HEADERS
        ) as client:
            resp = await client.get(
                GSXT_SEARCH_URL,
                params={"searchword": query},
            )
            if resp.status_code != 200:
                logger.warning("GSXT returned HTTP %s", resp.status_code)
                return []
            return _parse_search_results(resp.text)
    except Exception:
        logger.exception("GSXT request failed")
        return []


def _parse_search_results(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    results = []
    for item in soup.select(".search-result .search-list, .result-item"):
        name_tag = item.select_one("a.search-list-title, .result-title a")
        if not name_tag:
            continue
        name = name_tag.get_text(strip=True)
        # Extract registration number if present
        reg_text = item.get_text()
        reg_match = re.search(
            r"统一社会信用代码[：:\s]*([A-Z0-9]{18})", reg_text
        )
        reg_number = reg_match.group(1) if reg_match else ""

        status_match = re.search(r"(存续|在营|吊销|注销)", reg_text)
        status = status_match.group(1) if status_match else ""

        results.append({
            "name": name,
            "registration_number": reg_number,
            "status": status,
        })
    return results


async def get_company_from_gsxt(query: str) -> CompanyInfo | None:
    """Try to get basic company info from GSXT search results."""
    results = await search_gsxt(query)
    if not results:
        return None

    r = results[0]
    status_str = r.get("status", "")
    if "存续" in status_str or "在营" in status_str:
        status = CompanyStatus.ACTIVE
    elif "吊销" in status_str:
        status = CompanyStatus.REVOKED
    elif "注销" in status_str:
        status = CompanyStatus.CANCELLED
    else:
        status = CompanyStatus.UNKNOWN

    return CompanyInfo(
        name=r.get("name", ""),
        registration_number=r.get("registration_number", ""),
        status=status,
        data_source="GSXT (国家企业信用信息公示系统)",
    )
