"""Risk analysis and debt-recovery potential assessment."""

from __future__ import annotations

from models.company import CompanyInfo, CompanyStatus


def assess_collection_potential(company: CompanyInfo) -> dict:
    """
    Evaluate the likelihood of successful debt recovery.
    Returns a dict with score (0-100), rating, and factors.
    """
    score = 50  # baseline
    factors: list[str] = []

    # Company status
    if company.status == CompanyStatus.ACTIVE:
        score += 15
        factors.append("✅ Компания действующая (存续/在营)")
    elif company.status == CompanyStatus.REVOKED:
        score -= 30
        factors.append("🚫 Лицензия аннулирована (吊销)")
    elif company.status == CompanyStatus.CANCELLED:
        score -= 40
        factors.append("🚫 Компания ликвидирована (注销)")
    else:
        factors.append("⚠️ Статус компании не определён")

    # Registered capital
    capital = _parse_capital(company.registered_capital)
    if capital and capital >= 10_000_000:
        score += 10
        factors.append(f"✅ Высокий уставный капитал: {company.registered_capital}")
    elif capital and capital >= 1_000_000:
        score += 5
        factors.append(f"➡️ Средний уставный капитал: {company.registered_capital}")
    elif capital and capital > 0:
        score -= 5
        factors.append(f"⚠️ Низкий уставный капитал: {company.registered_capital}")

    # Blacklist / violations
    if company.is_on_blacklist:
        score -= 20
        factors.append("🚫 Компания в чёрном списке")
    if company.has_abnormal_operations:
        score -= 15
        factors.append("⚠️ Аномальная операционная деятельность")
    if company.has_serious_violations:
        score -= 20
        factors.append("🚫 Серьёзные нарушения")

    # Dishonest debtor records
    if company.dishonest_records > 0:
        score -= 25
        factors.append(
            f"🚫 Записи о недобросовестном должнике: {company.dishonest_records}"
        )

    # Enforcement records
    if company.enforcement_records > 0:
        penalty = min(company.enforcement_records * 5, 20)
        score -= penalty
        factors.append(
            f"⚠️ Исполнительные производства: {company.enforcement_records}"
        )

    # Court cases
    if company.court_cases:
        defendant_cases = sum(
            1 for c in company.court_cases if "被告" in c.role or "被执行" in c.role
        )
        if defendant_cases > 3:
            score -= 15
            factors.append(f"⚠️ Выступает ответчиком в {defendant_cases} делах")
        elif defendant_cases > 0:
            score -= 5
            factors.append(f"➡️ Выступает ответчиком в {defendant_cases} делах")

    # Company age (established date)
    if company.established_date:
        try:
            year = int(company.established_date[:4])
            age = 2026 - year
            if age >= 5:
                score += 5
                factors.append(f"✅ Компания работает {age} лет")
            elif age < 2:
                score -= 5
                factors.append(f"⚠️ Молодая компания ({age} лет)")
        except (ValueError, IndexError):
            pass

    # Shareholders
    if company.shareholders:
        score += 3
        factors.append(f"ℹ️ Найдена информация об учредителях ({len(company.shareholders)})")

    # Clamp score
    score = max(0, min(100, score))

    # Rating
    if score >= 75:
        rating = "🟢 ВЫСОКИЙ — хорошие шансы на взыскание"
    elif score >= 50:
        rating = "🟡 СРЕДНИЙ — взыскание возможно, но есть риски"
    elif score >= 25:
        rating = "🟠 НИЗКИЙ — значительные риски при взыскании"
    else:
        rating = "🔴 ОЧЕНЬ НИЗКИЙ — взыскание крайне затруднительно"

    return {
        "score": score,
        "rating": rating,
        "factors": factors,
    }


def _parse_capital(capital_str: str) -> float | None:
    """Parse registered capital string like '1000万人民币' to float."""
    if not capital_str:
        return None
    import re
    # Remove spaces
    s = capital_str.replace(" ", "").replace(",", "")
    # Try to extract number with 万 multiplier
    m = re.search(r"([\d.]+)\s*万", s)
    if m:
        return float(m.group(1)) * 10_000
    # Try plain number
    m = re.search(r"([\d.]+)", s)
    if m:
        return float(m.group(1))
    return None
