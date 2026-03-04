"""Format company data into Telegram-friendly messages."""

from __future__ import annotations

from models.company import CompanyInfo


def format_company_report(data: dict) -> str:
    """Build a multi-section text report from search results."""
    if not data.get("found"):
        return (
            "❌ *Компания не найдена*\n\n"
            f"Запрос: `{_esc(data.get('query', ''))}`\n\n"
            "Проверьте правильность названия или "
            "统一社会信用代码 \\(USCC\\)\\."
        )

    company: CompanyInfo = data["company"]
    analysis: dict = data["analysis"]

    sections = [
        _section_header(company, data.get("query", "")),
        _section_basic(company),
        _section_shareholders(company),
        _section_key_persons(company),
        _section_courts(company),
        _section_risks(company),
        _section_analysis(analysis),
        _section_footer(company),
    ]
    return "\n".join(s for s in sections if s)


def format_search_results(results: list[dict]) -> str:
    """Format a list of search results for the user to pick."""
    if not results:
        return "Ничего не найдено."
    lines = ["🔍 *Результаты поиска:*\n"]
    for i, r in enumerate(results, 1):
        name = r.get("name", "—")
        number = r.get("company_number", r.get("registration_number", ""))
        status = r.get("status", "")
        line = f"{i}\\. *{_esc(name)}*"
        if number:
            line += f"\n   📋 `{_esc(number)}`"
        if status:
            line += f" — {_esc(status)}"
        lines.append(line)
    return "\n".join(lines)


# ── Section builders ────────────────────────────────────────────────

def _section_header(c: CompanyInfo, query: str) -> str:
    return (
        f"🏢 *ОТЧЁТ О КОМПАНИИ*\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Запрос: `{_esc(query)}`\n"
    )


def _section_basic(c: CompanyInfo) -> str:
    lines = ["\n📌 *Основная информация*"]
    _add(lines, "Название", c.name)
    _add(lines, "Название (EN)", c.name_en)
    _add(lines, "USCC / Рег\\. номер", c.registration_number)
    _add(lines, "Статус", c.status.value if c.status else "")
    _add(lines, "Законный представитель", c.legal_representative)
    _add(lines, "Дата регистрации", c.established_date)
    _add(lines, "Уставный капитал", c.registered_capital)
    _add(lines, "Оплаченный капитал", c.paid_in_capital)
    _add(lines, "Тип компании", c.company_type)
    _add(lines, "Отрасль", c.industry)
    _add(lines, "Адрес", c.address)
    if c.business_scope:
        scope = c.business_scope[:200]
        lines.append(f"  Сфера деятельности: {_esc(str(scope))}")
    return "\n".join(lines)


def _section_shareholders(c: CompanyInfo) -> str:
    if not c.shareholders:
        return "\n👥 *Учредители / акционеры*\nДанные не найдены в открытых источниках\\."
    lines = ["\n👥 *Учредители / акционеры*"]
    for s in c.shareholders[:10]:
        line = f"  • {_esc(s.name)}"
        if s.ratio:
            line += f" — {_esc(s.ratio)}"
        if s.contribution:
            line += f" \\({_esc(s.contribution)}\\)"
        lines.append(line)
    if len(c.shareholders) > 10:
        lines.append(f"  _\\.\\.\\.и ещё {len(c.shareholders) - 10}_")
    return "\n".join(lines)


def _section_key_persons(c: CompanyInfo) -> str:
    if not c.key_persons:
        return "\n👔 *Руководство*\nДанные не найдены в открытых источниках\\."
    lines = ["\n👔 *Руководство*"]
    for p in c.key_persons[:10]:
        line = f"  • {_esc(p.name)}"
        if p.position:
            line += f" — {_esc(p.position)}"
        lines.append(line)
    return "\n".join(lines)


def _section_courts(c: CompanyInfo) -> str:
    if not c.court_cases:
        return "\n⚖️ *Судебные дела*\nДанные не найдены в открытых источниках\\."
    lines = [f"\n⚖️ *Судебные дела* \\(найдено: {len(c.court_cases)}\\)"]
    for case in c.court_cases[:5]:
        parts = []
        if case.case_number:
            parts.append(f"`{_esc(case.case_number)}`")
        if case.court:
            parts.append(_esc(case.court))
        if case.date:
            parts.append(_esc(case.date))
        if case.role:
            parts.append(f"роль: {_esc(case.role)}")
        if case.amount:
            parts.append(f"сумма: {_esc(case.amount)}")
        lines.append("  • " + " \\| ".join(parts))
    if len(c.court_cases) > 5:
        lines.append(f"  _\\.\\.\\.и ещё {len(c.court_cases) - 5} дел_")
    return "\n".join(lines)


def _section_risks(c: CompanyInfo) -> str:
    lines = ["\n🚨 *Факторы риска*"]
    flags = []
    if c.is_on_blacklist:
        flags.append("🚫 Компания в чёрном списке")
    if c.has_abnormal_operations:
        flags.append("⚠️ Аномальная операционная деятельность \\(经营异常\\)")
    if c.has_serious_violations:
        flags.append("🚫 Серьёзные нарушения \\(严重违法\\)")
    if c.dishonest_records > 0:
        flags.append(f"🚫 Недобросовестный должник \\(失信被执行人\\): {c.dishonest_records} записей")
    if c.enforcement_records > 0:
        flags.append(f"⚠️ Исполнительные производства: {c.enforcement_records}")
    if not flags:
        flags.append("✅ Негативных факторов не выявлено")
    lines.extend(f"  {f}" for f in flags)
    return "\n".join(lines)


def _section_analysis(analysis: dict) -> str:
    lines = [
        f"\n💰 *Потенциал взыскания*",
        f"  Оценка: *{analysis['score']}/100*",
        f"  {_esc(analysis['rating'])}",
        "",
        "  Факторы:",
    ]
    for f in analysis.get("factors", []):
        lines.append(f"  {_esc(f)}")
    return "\n".join(lines)


def _section_footer(c: CompanyInfo) -> str:
    lines = ["\n━━━━━━━━━━━━━━━━━━━━━"]
    if c.data_source:
        lines.append(f"📡 Источники: {_esc(c.data_source)}")
    if c.query_time:
        lines.append(f"🕐 Время запроса: {_esc(c.query_time)}")
    lines.append(
        "\n⚠️ _Данные получены из открытых источников и могут быть неполными\\. "
        "Для юридически значимых решений рекомендуется дополнительная проверка\\._"
    )
    return "\n".join(lines)


# ── Helpers ─────────────────────────────────────────────────────────

def _add(lines: list[str], label: str, value: str) -> None:
    if value:
        lines.append(f"  {label}: {_esc(value)}")


def _esc(text: str) -> str:
    """Escape special chars for Telegram MarkdownV2."""
    if not text:
        return ""
    special = r"_[]()~`>#+-=|{}.!"
    result = []
    for ch in str(text):
        if ch in special:
            result.append(f"\\{ch}")
        else:
            result.append(ch)
    return "".join(result)
