"""OpenCorporates API client — free tier, basic Chinese company info."""

from __future__ import annotations

import httpx

from models.company import CompanyInfo, CompanyStatus, Shareholder, KeyPerson

API_BASE = "https://api.opencorporates.com/v0.4"
JURISDICTION = "cn"


async def search_company(query: str) -> list[dict]:
    """Search OpenCorporates for Chinese companies matching *query*."""
    url = f"{API_BASE}/companies/search"
    params = {
        "q": query,
        "jurisdiction_code": JURISDICTION,
        "per_page": 5,
    }
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, params=params)
        if resp.status_code != 200:
            return []
        data = resp.json()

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


async def get_company_details(company_number: str) -> CompanyInfo | None:
    """Fetch detailed info from OpenCorporates by company number."""
    url = f"{API_BASE}/companies/{JURISDICTION}/{company_number}"
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url)
        if resp.status_code != 200:
            return None
        data = resp.json()

    c = data.get("results", {}).get("company", {})
    if not c:
        return None

    status_raw = (c.get("current_status") or "").lower()
    if "active" in status_raw or "存续" in status_raw:
        status = CompanyStatus.ACTIVE
    elif "revoke" in status_raw or "吊销" in status_raw:
        status = CompanyStatus.REVOKED
    elif "cancel" in status_raw or "注销" in status_raw:
        status = CompanyStatus.CANCELLED
    else:
        status = CompanyStatus.UNKNOWN

    info = CompanyInfo(
        name=c.get("name", ""),
        registration_number=c.get("company_number", ""),
        status=status,
        established_date=c.get("incorporation_date", ""),
        address=c.get("registered_address_in_full", ""),
        company_type=c.get("company_type", ""),
        business_scope=c.get("industry_codes", ""),
        data_source="OpenCorporates (open data)",
    )

    for officer in c.get("officers", []) or []:
        o = officer.get("officer", {})
        info.key_persons.append(KeyPerson(
            name=o.get("name", ""),
            position=o.get("position", ""),
        ))

    return info
