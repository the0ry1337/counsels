"""
Court records search for Chinese companies.

Data sources:
- 中国裁判文书网 (China Judgements Online) — wenshu.court.gov.cn
- 中国执行信息公开网 (Enforcement info) — zxgk.court.gov.cn
- 信用中国 (Credit China) — creditchina.gov.cn

These sites have heavy anti-scraping protections. This module provides
best-effort scraping and falls back gracefully when blocked.
"""

from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from models.company import CourtCase

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}


async def search_court_cases(company_name: str) -> list[CourtCase]:
    """Search for court cases involving the given company."""
    cases: list[CourtCase] = []

    # Try Credit China for enforcement / dishonest records
    credit_cases = await _search_credit_china(company_name)
    cases.extend(credit_cases)

    return cases


async def _search_credit_china(company_name: str) -> list[CourtCase]:
    """Search creditchina.gov.cn for enforcement / black-list records."""
    url = "https://www.creditchina.gov.cn/api/company_search"
    try:
        async with httpx.AsyncClient(
            timeout=10, follow_redirects=True, headers=HEADERS
        ) as client:
            resp = await client.get(url, params={"keyword": company_name})
            if resp.status_code != 200:
                return []
            data = resp.json()
    except Exception:
        return []

    cases = []
    for record in data.get("data", {}).get("list", []):
        cases.append(CourtCase(
            case_number=record.get("caseNo", ""),
            court=record.get("courtName", ""),
            date=record.get("caseDate", ""),
            role=record.get("partyRole", ""),
            amount=record.get("amount", ""),
            case_type=record.get("caseType", ""),
            status=record.get("status", ""),
        ))
    return cases


async def check_dishonest_debtor(company_name: str) -> list[dict]:
    """
    Check if the company is on the dishonest debtor list (失信被执行人).
    Source: zxgk.court.gov.cn
    """
    url = "https://zxgk.court.gov.cn/shixin/"
    try:
        async with httpx.AsyncClient(
            timeout=10, follow_redirects=True, headers=HEADERS
        ) as client:
            resp = await client.post(
                url,
                data={"pName": company_name, "pCardNum": "", "selectCourtId": "0"},
            )
            if resp.status_code != 200:
                return []
            # Parse response
            data = resp.json() if "application/json" in resp.headers.get("content-type", "") else {}
            return data.get("data", []) if isinstance(data, dict) else []
    except Exception:
        return []
