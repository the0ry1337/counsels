"""
Main orchestrator — aggregates data from all available sources.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime

from models.company import CompanyInfo
from services import opencorporates, gsxt_scraper, court_search
from services.analysis import assess_collection_potential

logger = logging.getLogger(__name__)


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
    source_errors: list[str] = []

    # 1. Try GSXT first (most authoritative)
    logger.info("Searching GSXT for: %s", query)
    gsxt_info = await gsxt_scraper.get_company_from_gsxt(query)
    if gsxt_info:
        logger.info("GSXT returned data for: %s", query)
    else:
        logger.warning("GSXT returned no data for: %s", query)
        source_errors.append("GSXT (国家企业信用信息公示系统): заблокирован / недоступен")

    # 2. Try OpenCorporates
    logger.info("Searching OpenCorporates for: %s", query)
    oc_results = await opencorporates.search_company(query)

    oc_info: CompanyInfo | None = None
    if oc_results:
        search_results = oc_results
        logger.info("OpenCorporates found %d results for: %s", len(oc_results), query)
        # Get details for the first match
        first = oc_results[0]
        if first.get("company_number"):
            oc_info = await opencorporates.get_company_details(
                first["company_number"]
            )
    else:
        logger.warning("OpenCorporates returned no results for: %s", query)
        if not os.environ.get("OPENCORPORATES_API_KEY"):
            source_errors.append(
                "OpenCorporates: API-ключ не установлен "
                "(установите OPENCORPORATES_API_KEY)"
            )
        else:
            source_errors.append("OpenCorporates: компания не найдена в базе")

    # 3. Merge data: prefer GSXT, fill gaps from OpenCorporates
    company = _merge(gsxt_info, oc_info)

    if not company:
        not_found_msg = "Компания не найдена. Проверьте правильность названия или номера."
        if source_errors:
            not_found_msg += "\n\nПричины:\n• " + "\n• ".join(source_errors)
            not_found_msg += (
                "\n\n💡 Совет: установите переменную окружения "
                "OPENCORPORATES_API_KEY для доступа к данным. "
                "Бесплатная регистрация: https://opencorporates.com/users/sign_up"
            )
        return {
            "found": False,
            "query": query,
            "message": not_found_msg,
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
