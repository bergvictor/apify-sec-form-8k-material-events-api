"""Apify Actor entry point for SEC Form 8-K Material Events, M&A & Cyber Breaches API."""
from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import httpx
from apify import Actor

from .parser import (
    build_efts_queries,
    filter_unseen_filings,
    is_primary_hit,
    matches_filters,
    merge_seen_keys,
    normalize_8k_hit,
    normalize_item_codes,
    utc_now_iso,
)

EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
HEADERS = {
    "User-Agent": "VImplementResearch/1.0 (victor.berg@vimplement.com)",
    "Accept": "application/json",
}
SEEN_STORE_DEFAULT = "sec-form-8k-seen"
SEEN_KEY = "seen_8k_accessions"
REQUEST_INTERVAL_SECS = 0.15
EFTS_PAGE_SIZE = 100
MAX_LAZY_PAGES = 20
MAX_SEARCH_PAGES = 6
MAX_SEEN_KEYS = 20000


class _RatePacer:
    """Spaces SEC EDGAR requests >=0.15s apart (<=6.67 req/s, well under SEC's 10 req/s cap)."""

    def __init__(self, interval: float = REQUEST_INTERVAL_SECS) -> None:
        self._interval = interval
        self._lock = asyncio.Lock()
        self._next_at = 0.0

    async def wait(self) -> None:
        async with self._lock:
            loop = asyncio.get_running_loop()
            now = loop.time()
            if now < self._next_at:
                await asyncio.sleep(self._next_at - now)
                now = loop.time()
            self._next_at = now + self._interval


async def _fetch_efts_page(
    client: httpx.AsyncClient,
    pacer: _RatePacer,
    *,
    efts_q: str,
    start_date: str,
    end_date: str,
    offset: int,
) -> tuple[list[dict[str, Any]], int]:
    params: dict[str, Any] = {
        "forms": "8-K",
        "dateRange": "custom",
        "startdt": start_date,
        "enddt": end_date,
        "from": offset,
        "size": EFTS_PAGE_SIZE,
    }
    if efts_q:
        params["q"] = efts_q

    for attempt in range(3):
        await pacer.wait()
        try:
            r = await client.get(EFTS_URL, params=params, timeout=20.0)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                await asyncio.sleep(1.0 * (2**attempt))
                continue
            r.raise_for_status()
            payload = r.json()
            hits_obj = payload.get("hits") or {}
            batch = hits_obj.get("hits") or []
            total_obj = hits_obj.get("total")
            total = int(total_obj.get("value", 0)) if isinstance(total_obj, dict) else int(total_obj or 0)
            return batch, total
        except Exception as exc:
            if attempt < 2:
                await asyncio.sleep(1.0 * (2**attempt))
                continue
            Actor.log.warning(f"SEC EFTS search error (q={efts_q!r}, from={offset}): {exc}")
            return [], 0
    return [], 0


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}

        query = str(inp.get("query") or "").strip()
        item_codes = normalize_item_codes(inp.get("itemCodes"))
        days_back = max(1, min(365, int(inp.get("daysBack", 7) or 7)))
        include_amendments = bool(inp.get("includeAmendments", False))
        max_filings = max(1, min(500, int(inp.get("maxFilings", 25) or 25)))
        only_new = bool(inp.get("onlyNew", False))
        kv_store_name = str(inp.get("kvStoreName") or SEEN_STORE_DEFAULT).strip() or SEEN_STORE_DEFAULT

        today = dt.date.today()
        start_date = (today - dt.timedelta(days=days_back)).isoformat()
        end_date = today.isoformat()
        efts_queries = build_efts_queries(query, item_codes)
        item_code_set = set(item_codes)
        fetched_at = utc_now_iso()

        seen_store = None
        seen_list: list[str] = []
        seen_keys: set[str] = set()
        if only_new:
            seen_store = await Actor.open_key_value_store(name=kv_store_name)
            prev = await seen_store.get_value(SEEN_KEY)
            if isinstance(prev, list):
                seen_list = [str(x) for x in prev if str(x).strip()]
                seen_keys = set(seen_list)

        pacer = _RatePacer(REQUEST_INTERVAL_SECS)
        pushed_rows: list[dict[str, Any]] = []
        new_keys: list[str] = []
        run_seen: set[str] = set(seen_keys) if only_new else set()
        total_available = 0
        pages_fetched = 0
        budget_exhausted = False

        async def _emit_records(records: list[dict[str, Any]]) -> None:
            nonlocal budget_exhausted
            fresh = filter_unseen_filings(records, run_seen, only_new=True)
            for rec in fresh:
                if len(pushed_rows) >= max_filings or budget_exhausted:
                    break
                await Actor.push_data(rec)
                pushed_rows.append(rec)
                adsh = rec["accessionNumber"]
                run_seen.add(adsh)
                new_keys.append(adsh)
                try:
                    charge_res = await Actor.charge("filing", count=1)
                    if getattr(charge_res, "event_charge_limit_reached", False):
                        budget_exhausted = True
                        break
                except Exception:
                    pass

        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0) as client:
            if efts_queries == [""]:
                # Market-wide EFTS feed is already sorted newest-first; paginate lazily until maxFilings.
                for page in range(MAX_LAZY_PAGES):
                    if len(pushed_rows) >= max_filings or budget_exhausted:
                        break
                    batch, total = await _fetch_efts_page(
                        client,
                        pacer,
                        efts_q="",
                        start_date=start_date,
                        end_date=end_date,
                        offset=page * EFTS_PAGE_SIZE,
                    )
                    if not batch:
                        break
                    pages_fetched += 1
                    total_available = max(total_available, total)

                    matched: list[dict[str, Any]] = []
                    for hit in batch:
                        rec = normalize_8k_hit(hit, fetched_at=fetched_at)
                        if rec and matches_filters(
                            rec,
                            item_codes=item_code_set,
                            include_amendments=include_amendments,
                        ):
                            matched.append(rec)
                    await _emit_records(matched)

                    if len(batch) < EFTS_PAGE_SIZE or (page + 1) * EFTS_PAGE_SIZE >= total:
                        break
            else:
                # EFTS ranks `q=` results by relevance and may return exhibit hits; collect, prefer primary 8-K, sort newest-first.
                by_adsh: dict[str, tuple[bool, dict[str, Any]]] = {}
                max_pages = MAX_SEARCH_PAGES if max_filings <= 100 else min(MAX_LAZY_PAGES, (max_filings // 50) + 4)
                for efts_q in efts_queries:
                    q_total = 0
                    for page in range(max_pages):
                        batch, total = await _fetch_efts_page(
                            client,
                            pacer,
                            efts_q=efts_q,
                            start_date=start_date,
                            end_date=end_date,
                            offset=page * EFTS_PAGE_SIZE,
                        )
                        if not batch:
                            break
                        pages_fetched += 1
                        q_total = max(q_total, total)

                        for hit in batch:
                            rec = normalize_8k_hit(hit, fetched_at=fetched_at)
                            if not rec or not matches_filters(
                                rec,
                                item_codes=item_code_set,
                                include_amendments=include_amendments,
                            ):
                                continue
                            adsh = rec["accessionNumber"]
                            primary = is_primary_hit(hit)
                            prev_entry = by_adsh.get(adsh)
                            if prev_entry is None or (primary and not prev_entry[0]):
                                by_adsh[adsh] = (primary, rec)

                        if len(batch) < EFTS_PAGE_SIZE or (page + 1) * EFTS_PAGE_SIZE >= total:
                            break
                    total_available += q_total

                ordered = [rec for _, rec in by_adsh.values()]
                ordered.sort(
                    key=lambda r: (str(r.get("filingDate") or ""), str(r.get("accessionNumber") or "")),
                    reverse=True,
                )
                await _emit_records(ordered)

        if only_new and seen_store is not None and new_keys:
            updated = merge_seen_keys(seen_list, new_keys, max_size=MAX_SEEN_KEYS)
            await seen_store.set_value(SEEN_KEY, updated)

        by_category: dict[str, int] = {}
        by_item: dict[str, int] = {}
        for rec in pushed_rows:
            for cat in rec.get("eventCategories") or []:
                by_category[cat] = by_category.get(cat, 0) + 1
            for code in rec.get("items") or []:
                by_item[code] = by_item.get(code, 0) + 1

        await Actor.set_value(
            "OUTPUT",
            {
                "ok": len(pushed_rows),
                "total": len(pushed_rows),
                "totalAvailable": total_available,
                "pagesFetched": pages_fetched,
                "byCategory": by_category,
                "byItem": by_item,
                "filters": {
                    "query": query or None,
                    "itemCodes": item_codes,
                    "daysBack": days_back,
                    "includeAmendments": include_amendments,
                    "maxFilings": max_filings,
                    "onlyNew": only_new,
                },
            },
        )
