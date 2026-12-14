"""Pure SEC EDGAR Form 8-K parsing, item mapping, URL, filter, and deduplication helpers."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

ITEM_LABELS: dict[str, str] = {
    "1.01": "Entry into Material Definitive Agreement",
    "1.02": "Termination of Material Agreement",
    "1.03": "Bankruptcy or Receivership",
    "1.04": "Mine Safety Reporting",
    "1.05": "Material Cybersecurity Incidents",
    "2.01": "Completion of Acquisition or Disposition of Assets",
    "2.02": "Results of Operations and Financial Condition",
    "2.03": "Creation of Direct Financial Obligation",
    "2.04": "Triggering Events Accelerating Financial Obligation",
    "2.05": "Exit or Disposal Activities",
    "2.06": "Material Impairments",
    "3.01": "Notice of Delisting",
    "3.02": "Unregistered Sales of Equity Securities",
    "3.03": "Material Modification to Rights of Security Holders",
    "4.01": "Changes in Registrant Certifying Accountant",
    "4.02": "Non-Reliance on Previously Issued Financial Statements",
    "5.01": "Changes in Control of Registrant",
    "5.02": "Departure/Election of Directors or Principal Officers",
    "5.03": "Amendments to Articles/Bylaws",
    "5.04": "Temporary Suspension of Employee Benefit Plan Trading",
    "5.05": "Amendments to Code of Ethics",
    "5.06": "Change in Shell Company Status",
    "5.07": "Submission of Matters to Vote",
    "5.08": "Shareholder Director Nominations",
    "6.01": "ABS Informational and Computational Material",
    "6.02": "Change of Servicer or Trustee",
    "6.03": "Change in Credit Enhancement or External Support",
    "6.04": "Failure to Make a Required Distribution",
    "6.05": "Securities Act Updating Disclosure",
    "7.01": "Regulation FD Disclosure",
    "8.01": "Other Events",
    "9.01": "Financial Statements and Exhibits",
}

ITEM_CATEGORIES: dict[str, str] = {
    "1.01": "ma_deal",
    "1.02": "agreement_termination",
    "1.03": "bankruptcy",
    "1.05": "cyber_incident",
    "2.01": "ma_deal",
    "2.02": "earnings",
    "2.03": "financial_obligation",
    "2.04": "financial_obligation",
    "2.05": "impairment_restructuring",
    "2.06": "impairment_restructuring",
    "3.01": "delisting",
    "3.02": "equity_financing",
    "3.03": "equity_financing",
    "4.01": "auditor_change",
    "4.02": "restatement",
    "5.01": "ma_deal",
    "5.02": "leadership_change",
    "5.03": "governance",
    "5.05": "governance",
    "5.07": "governance",
    "5.08": "governance",
    "7.01": "reg_fd",
    "8.01": "other_events",
}

_RE_ITEM_PREFIX = re.compile(r"^item\s+", re.IGNORECASE)
_RE_TRAILING_CIK = re.compile(r"\s*\(CIK\s+\d+\)\s*$", re.IGNORECASE)
_RE_TRAILING_PARENS = re.compile(r"\s+\(([^()]+)\)\s*$")
_RE_TICKER_TOKEN = re.compile(r"^[A-Z0-9][A-Z0-9.-]{0,9}$")


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_item_code(raw: str | None) -> str:
    val = _RE_ITEM_PREFIX.sub("", str(raw or "").strip()).strip()
    return val


def normalize_item_codes(codes: list[str] | None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in codes or []:
        code = normalize_item_code(raw)
        if code and code not in seen:
            seen.add(code)
            out.append(code)
    return out


def map_item_labels(items: list[str]) -> list[str]:
    return [ITEM_LABELS.get(code, f"Item {code}") for code in items]


def map_event_categories(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for code in items:
        cat = ITEM_CATEGORIES.get(code)
        if cat and cat not in seen:
            seen.add(cat)
            out.append(cat)
    if not out and "9.01" in items:
        return ["exhibits"]
    return out


def parse_display_name(display_names: list[str] | str | None) -> tuple[str, str | None]:
    raw = ""
    if isinstance(display_names, list):
        raw = next((str(x).strip() for x in display_names if str(x or "").strip()), "")
    elif display_names:
        raw = str(display_names).strip()
    if not raw:
        return "", None

    cleaned = _RE_TRAILING_CIK.sub("", raw).strip()
    ticker: str | None = None
    m = _RE_TRAILING_PARENS.search(cleaned)
    if m:
        tokens = [t.strip() for t in m.group(1).split(",") if t.strip()]
        if tokens and all(
            _RE_TICKER_TOKEN.match(t) and any("A" <= ch <= "Z" for ch in t) for t in tokens
        ):
            ticker = tokens[0]
            cleaned = cleaned[: m.start()].strip()

    company_name = " ".join(cleaned.split())
    return company_name, ticker


def extract_doc_name(hit_id: str | None) -> str:
    raw = str(hit_id or "").strip()
    return raw.split(":", 1)[1].strip() if ":" in raw else ""


def build_sec_filing_url(
    cik: str | None,
    accession_number: str | None,
    doc_name: str = "",
) -> str | None:
    adsh = str(accession_number or "").strip()
    adsh_nodash = adsh.replace("-", "")
    if not adsh_nodash:
        return None

    cik_digits = "".join(ch for ch in str(cik or "") if ch.isdigit())
    if not cik_digits or int(cik_digits) <= 0:
        prefix = adsh.split("-", 1)[0] if "-" in adsh else ""
        cik_digits = "".join(ch for ch in prefix if ch.isdigit())
    if not cik_digits or int(cik_digits) <= 0:
        return None

    cik_int = str(int(cik_digits))
    doc = str(doc_name or "").strip().lstrip("/")
    if doc:
        return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{adsh_nodash}/{doc}"
    return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{adsh_nodash}/{adsh}-index.htm"


def is_primary_hit(hit: dict[str, Any]) -> bool:
    src = hit.get("_source") or {}
    file_type = str(src.get("file_type") or "").strip().upper()
    if file_type in {"8-K", "8-K/A"}:
        return True
    return src.get("sequence") == 1


def build_efts_queries(query: str, item_codes: list[str]) -> list[str]:
    """Build cache-safe EFTS `q` queries without hitting EFTS 500 or Akamai `items=` cache collisions."""
    q_clean = str(query or "").strip()
    codes = normalize_item_codes(item_codes)
    if not q_clean and not codes:
        return [""]
    if q_clean and not codes:
        return [q_clean]
    if not q_clean and codes:
        return [" OR ".join(f'"Item {c}"' for c in codes)]
    # EFTS returns HTTP 500 on parenthesized `(A OR B) C` queries, so fan out per item code up to 4.
    if len(codes) <= 4:
        return [f'"Item {c}" {q_clean}' for c in codes]
    return [q_clean]


def _first_str(values: Any) -> str | None:
    if isinstance(values, list):
        for item in values:
            val = str(item or "").strip()
            if val:
                return val
        return None
    val = str(values or "").strip()
    return val or None


def normalize_8k_hit(hit: dict[str, Any], *, fetched_at: str | None = None) -> dict[str, Any] | None:
    src = hit.get("_source") or {}
    adsh = str(src.get("adsh") or "").strip()
    if not adsh:
        return None

    raw_cik = _first_str(src.get("ciks"))
    cik_digits = "".join(ch for ch in str(raw_cik or "") if ch.isdigit())
    cik = cik_digits.zfill(10) if cik_digits and int(cik_digits) > 0 else None

    company_name, ticker = parse_display_name(src.get("display_names"))
    form_type = str(src.get("form") or _first_str(src.get("root_forms")) or "8-K").strip().upper()
    filing_date = str(src.get("file_date") or "").strip() or None
    period_of_report = str(src.get("period_ending") or "").strip() or None
    items = normalize_item_codes(src.get("items"))
    doc_name = extract_doc_name(hit.get("_id"))

    return {
        "accessionNumber": adsh,
        "cik": cik,
        "companyName": company_name,
        "ticker": ticker,
        "formType": form_type,
        "filingDate": filing_date,
        "periodOfReport": period_of_report,
        "items": items,
        "itemLabels": map_item_labels(items),
        "eventCategories": map_event_categories(items),
        "secFilingUrl": build_sec_filing_url(cik, adsh, doc_name),
        "fileDescription": str(src.get("file_description") or "").strip() or None,
        "stateOfIncorp": _first_str(src.get("inc_states")),
        "sic": _first_str(src.get("sics")),
        "fetchedAt": fetched_at or utc_now_iso(),
    }


def matches_filters(
    record: dict[str, Any],
    *,
    item_codes: set[str],
    include_amendments: bool,
) -> bool:
    form_type = str(record.get("formType") or "").strip().upper()
    if not include_amendments and form_type.endswith("/A"):
        return False
    if item_codes:
        rec_items = set(record.get("items") or [])
        if not (rec_items & item_codes):
            return False
    return True


def filter_unseen_filings(
    records: list[dict[str, Any]],
    seen_keys: set[str],
    *,
    only_new: bool,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    batch_seen: set[str] = set()
    for rec in records:
        adsh = str(rec.get("accessionNumber") or "").strip()
        if not adsh or adsh in batch_seen or (only_new and adsh in seen_keys):
            continue
        batch_seen.add(adsh)
        out.append(rec)
    return out


def merge_seen_keys(existing: list[str], new_keys: list[str], max_size: int = 20000) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for key in existing + new_keys:
        if key and key not in seen:
            seen.add(key)
            merged.append(key)
    return merged[-max_size:]
