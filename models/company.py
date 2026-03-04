from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CompanyStatus(str, Enum):
    ACTIVE = "存续/在营"
    REVOKED = "吊销"
    CANCELLED = "注销"
    UNKNOWN = "未知"


@dataclass
class Shareholder:
    name: str
    contribution: str = ""
    ratio: str = ""
    shareholder_type: str = ""  # 自然人 / 法人


@dataclass
class KeyPerson:
    name: str
    position: str = ""


@dataclass
class CourtCase:
    case_number: str = ""
    court: str = ""
    date: str = ""
    role: str = ""  # 原告/被告/第三人
    amount: str = ""
    case_type: str = ""
    status: str = ""


@dataclass
class FinancialSnapshot:
    registered_capital: str = ""
    paid_in_capital: str = ""
    revenue: str = ""
    net_profit: str = ""
    total_assets: str = ""
    total_liabilities: str = ""
    year: str = ""


@dataclass
class CompanyInfo:
    name: str = ""
    name_en: str = ""
    registration_number: str = ""  # 统一社会信用代码
    legal_representative: str = ""
    status: CompanyStatus = CompanyStatus.UNKNOWN
    established_date: str = ""
    registered_capital: str = ""
    paid_in_capital: str = ""
    company_type: str = ""
    industry: str = ""
    address: str = ""
    business_scope: str = ""
    approval_date: str = ""
    valid_from: str = ""
    valid_to: str = ""

    shareholders: list[Shareholder] = field(default_factory=list)
    key_persons: list[KeyPerson] = field(default_factory=list)
    court_cases: list[CourtCase] = field(default_factory=list)
    financials: Optional[FinancialSnapshot] = None

    # Risk indicators
    is_on_blacklist: bool = False
    has_abnormal_operations: bool = False
    has_serious_violations: bool = False
    enforcement_records: int = 0
    dishonest_records: int = 0  # 失信被执行人

    data_source: str = ""
    query_time: str = ""
