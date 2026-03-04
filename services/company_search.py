"""
Main orchestrator — aggregates data from all available sources.
"""

from __future__ import annotations

import re
from datetime import datetime

from models.company import CompanyInfo
from services import opencorporates, gsxt_scraper, court_search
from services.analysis import assess_collection_potential


def _looks_like_uscc(query: str) -> bool:
    """Check if *query* looks like a Unified Social Credit Code (统一社会信用代码)."""
    return bool(re.match(r"^[A-Z0-9]{15,18}$", query.strip()))


async def search(query: str) -> dict:
    """
    Search for a Chinese company by name or registration number.
    Returns a dict with company info and analysis.
    """
    query = query.strip()
    company: CompanyInfo | None = None
    search_results: list[dict] = []

    # 1. Try GSXT first (most authoritative)
    gsxt_info = await gsxt_scraper.get_company_from_gsxt(query)

    # 2. Try OpenCorporates
    oc_results = await opencorporates.search_company(query)

    oc_info: CompanyInfo | None = None
    if oc_results:
        search_results = oc_results
        # Get details for the first match
        first = oc_results[0]
        if first.get("company_number"):
            oc_info = await opencorporates.get_company_details(
                first["company_number"]
            )

    # 3. Merge data: prefer GSXT, fill gaps from OpenCorporates
    company = _merge(gsxt_info, oc_info)

    if not company:
        return {
            "found": False,
            "query": query,
            "message": "Компания не найдена. Проверьте правильность названия или номера.",
        }

    company.query_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 4. Court cases
    if company.name:
        company.court_cases = await court_search.search_court_cases(company.name)

    # Check dishonest debtor
    if company.name:
        dishonest = await court_search.check_dishonest_debtor(company.name)
        company.dishonest_records = len(dishonest)

    # 5. Analysis
    analysis = assess_collection_potential(company)

    return {
        "found": True,
        "query": query,
        "company": company,
        "analysis": analysis,
        "search_results": search_results[:5],
    }


def _merge(
    primary: CompanyInfo | None, secondary: CompanyInfo | None
) -> CompanyInfo | None:
    if primary and secondary:
        # Fill empty fields from secondary
        for field_name in [
            "name", "name_en", "registration_number", "legal_representative",
            "established_date", "registered_capital", "paid_in_capital",
            "company_type", "industry", "address", "business_scope",
        ]:
            if not getattr(primary, field_name) and getattr(secondary, field_name):
                setattr(primary, field_name, getattr(secondary, field_name))
        if not primary.key_persons and secondary.key_persons:
            primary.key_persons = secondary.key_persons
        if not primary.shareholders and secondary.shareholders:
            primary.shareholders = secondary.shareholders
        sources = []
        if primary.data_source:
            sources.append(primary.data_source)
        if secondary.data_source:
            sources.append(secondary.data_source)
        primary.data_source = " + ".join(sources)
        return primary
    return primary or secondary
