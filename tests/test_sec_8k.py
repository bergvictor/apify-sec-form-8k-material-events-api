from src.parser import (
    ITEM_LABELS,
    build_efts_queries,
    build_sec_filing_url,
    extract_doc_name,
    filter_unseen_filings,
    is_primary_hit,
    map_event_categories,
    map_item_labels,
    matches_filters,
    merge_seen_keys,
    normalize_8k_hit,
    normalize_item_codes,
    parse_display_name,
)


def test_item_labels_and_categories_mapping():
    required_codes = [
        "1.01", "1.02", "1.03", "1.05", "2.01", "2.02", "2.03", "2.05", "2.06",
        "3.01", "3.02", "4.01", "4.02", "5.01", "5.02", "5.03", "5.07", "7.01",
        "8.01", "9.01",
    ]
    for code in required_codes:
        assert code in ITEM_LABELS

    assert map_item_labels(["1.05", "5.02", "9.99"]) == [
        "Material Cybersecurity Incidents",
        "Departure/Election of Directors or Principal Officers",
        "Item 9.99",
    ]
    assert map_event_categories(["1.05", "7.01", "9.01"]) == ["cyber_incident", "reg_fd"]
    assert map_event_categories(["1.01", "2.01", "5.01"]) == ["ma_deal"]
    assert map_event_categories(["2.02", "5.02", "1.03", "4.02", "3.01"]) == [
        "earnings",
        "leadership_change",
        "bankruptcy",
        "restatement",
        "delisting",
    ]
    assert map_event_categories(["9.01"]) == ["exhibits"]


def test_parse_display_name_extracts_company_and_ticker():
    assert parse_display_name(["NVIDIA CORP  (NVDA)  (CIK 0001045810)"]) == ("NVIDIA CORP", "NVDA")
    assert parse_display_name(["AleAnna, Inc.  (ANNA, ANNAW)  (CIK 0001845123)"]) == ("AleAnna, Inc.", "ANNA")
    assert parse_display_name(["Athene Holding Ltd.  (ATHS, ATH-PA, ATH-PB)  (CIK 0001527469)"]) == (
        "Athene Holding Ltd.",
        "ATHS",
    )
    assert parse_display_name(["ALBANY INTERNATIONAL CORP /DE/  (AIN)  (CIK 0000819793)"]) == (
        "ALBANY INTERNATIONAL CORP /DE/",
        "AIN",
    )
    assert parse_display_name(["Private Holdings LLC  (CIK 0001999999)"]) == ("Private Holdings LLC", None)
    assert parse_display_name([]) == ("", None)


def test_build_sec_filing_url_formats_archive_and_index():
    assert extract_doc_name("0001104659-26-135614:iboc-20261202x8k.htm") == "iboc-20261202x8k.htm"
    assert (
        build_sec_filing_url("0000315709", "0001104659-26-135614", "iboc-20261202x8k.htm")
        == "https://www.sec.gov/Archives/edgar/data/315709/000110465926135614/iboc-20261202x8k.htm"
    )
    assert (
        build_sec_filing_url("0001045810", "0001045810-26-000012", "")
        == "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000012/0001045810-26-000012-index.htm"
    )
    assert (
        build_sec_filing_url(None, "0001045810-26-000012", "nvda-8k.htm")
        == "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000012/nvda-8k.htm"
    )
    assert build_sec_filing_url(None, "") is None


def test_normalize_8k_hit_and_item_filters():
    sample_hit = {
        "_id": "0001104659-26-135614:iboc-20261202x8k.htm",
        "_source": {
            "adsh": "0001104659-26-135614",
            "ciks": ["0000315709"],
            "display_names": ["INTERNATIONAL BANCSHARES CORP  (IBOC)  (CIK 0000315709)"],
            "form": "8-K",
            "file_type": "8-K",
            "sequence": 1,
            "file_date": "2026-12-08",
            "period_ending": "2026-12-02",
            "items": ["1.05", "7.01"],
            "file_description": "8-K",
            "inc_states": ["TX"],
            "sics": ["6022"],
        },
    }
    rec = normalize_8k_hit(sample_hit, fetched_at="2026-12-14T17:00:00Z")
    assert rec == {
        "accessionNumber": "0001104659-26-135614",
        "cik": "0000315709",
        "companyName": "INTERNATIONAL BANCSHARES CORP",
        "ticker": "IBOC",
        "formType": "8-K",
        "filingDate": "2026-12-08",
        "periodOfReport": "2026-12-02",
        "items": ["1.05", "7.01"],
        "itemLabels": ["Material Cybersecurity Incidents", "Regulation FD Disclosure"],
        "eventCategories": ["cyber_incident", "reg_fd"],
        "secFilingUrl": "https://www.sec.gov/Archives/edgar/data/315709/000110465926135614/iboc-20261202x8k.htm",
        "fileDescription": "8-K",
        "stateOfIncorp": "TX",
        "sic": "6022",
        "fetchedAt": "2026-12-14T17:00:00Z",
    }

    assert is_primary_hit(sample_hit) is True
    exhibit_hit = {"_source": {"file_type": "EX-99.1", "sequence": 2}}
    assert is_primary_hit(exhibit_hit) is False

    assert normalize_item_codes(["Item 1.05", " 5.02 ", "1.05"]) == ["1.05", "5.02"]
    assert matches_filters(rec, item_codes={"1.05"}, include_amendments=False) is True
    assert matches_filters(rec, item_codes={"5.02"}, include_amendments=False) is False

    amended = {**rec, "formType": "8-K/A"}
    assert matches_filters(amended, item_codes={"1.05"}, include_amendments=False) is False
    assert matches_filters(amended, item_codes={"1.05"}, include_amendments=True) is True


def test_build_efts_queries():
    assert build_efts_queries("", []) == [""]
    assert build_efts_queries("NVIDIA", []) == ["NVIDIA"]
    assert build_efts_queries("", ["1.05"]) == ['"Item 1.05"']
    assert build_efts_queries("", ["1.01", "2.01"]) == ['"Item 1.01" OR "Item 2.01"']
    assert build_efts_queries("ransomware", ["1.05"]) == ['"Item 1.05" ransomware']
    assert build_efts_queries("merger", ["1.01", "2.01"]) == ['"Item 1.01" merger', '"Item 2.01" merger']


def test_only_new_deduplication_and_merge():
    rows = [
        {"accessionNumber": "0001-26-000001"},
        {"accessionNumber": "0001-26-000002"},
        {"accessionNumber": "0001-26-000002"},
        {"accessionNumber": "0001-26-000003"},
    ]
    seen = {"0001-26-000001"}

    assert [r["accessionNumber"] for r in filter_unseen_filings(rows, seen, only_new=True)] == [
        "0001-26-000002",
        "0001-26-000003",
    ]
    assert [r["accessionNumber"] for r in filter_unseen_filings(rows, seen, only_new=False)] == [
        "0001-26-000001",
        "0001-26-000002",
        "0001-26-000003",
    ]
    assert merge_seen_keys(["a", "b"], ["b", "c", "d"], max_size=3) == ["b", "c", "d"]
