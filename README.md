# SEC Form 8-K Material Events, M&A & Cyber Breaches API

Fast, zero-proxy **US SEC EDGAR Form 8-K Material Events API** — extract real-time **Item 1.05 Material Cybersecurity Incidents**, **Item 5.02 CEO & C-Suite Departures**, **Item 1.01 / 2.01 M&A Deals & Material Agreements**, **Item 2.02 Earnings**, **Item 1.03 Bankruptcies**, **Item 4.02 Restatements**, and **Item 3.01 Delistings** directly from official SEC EDGAR EFTS at **`$6 / 1,000` filings** (`$0.006/filing`, `$0/mo` minimum).

> **Try free & compare before you automate:**
> - **Free Live Browser Checker (zero signup):** [Free Live SEC Form 8-K Material Events Lookup](https://vimplement-tools.pages.dev/sec-8k-events/)
> - **BOFU API Comparisons:** [SEC EDGAR API Alternative vs SEC-API.io & BamSEC](https://vimplement-tools.pages.dev/sec-edgar-api-alternative/) · [SecOps Cyber Breach Suite (8-K Item 1.05 + CISA KEV)](https://vimplement-tools.pages.dev/secops-cyber-threat-api/)
> - **Ecosystem & Setup:** [22 Free Tools](https://vimplement-tools.pages.dev) · [22 MIT n8n Workflows](https://vimplement-tools.pages.dev/n8n-templates/) · [22 Live APIs](https://apify.com/vimplement) · [Done-For-You 48h Pipeline Setup (`$299` flat)](https://vimplement-tools.pages.dev/dfy-setup/)

## Why Use This API vs `$49–$299/mo` SEC Filing Providers

| Feature | This Actor (`vimplement`) | SEC-API.io | BamSEC | DIY EDGAR Scripts |
| --- | --- | --- | --- | --- |
| **Pricing** | **`$6 / 1,000` filings** (`$0.006/filing`, `$0/mo`) | `$49 - $299/mo` subscription | `$69 - $159+/mo` seat fee | Engineering & hosting time |
| **Data Source** | Official SEC EDGAR EFTS (`efts.sec.gov`) | SEC EDGAR | SEC EDGAR | SEC EDGAR |
| **Proxies / API Keys** | **None required** | Paid API key required | Account login required | Manual User-Agent & retry pacing |
| **Item Labels & Categories** | **All official SEC 8-K items + clean `eventCategories`** | Raw codes | Web UI only | Manual lookup tables |
| **Ticker Extraction** | **Parsed cleanly from EDGAR `display_names`** | Yes | Yes | Messy regex parsing |
| **Delta Deduplication (`onlyNew`)** | **Built-in KV store (`seen_8k_accessions`)** | DIY | Email only | DIY database |
| **MCP + n8n Native** | **Yes** (Official MCP Registry + 1-click n8n workflows) | Custom HTTP | No | Custom HTTP |

## 10-Second Claude Code / Cursor MCP Setup

Add this to Claude Desktop, Claude Code, Cursor, VS Code, or Windsurf (or generate multi-Actor configs at **[vimplement-tools.pages.dev/mcp-server/](https://vimplement-tools.pages.dev/mcp-server/)**):

```json
{
  "mcpServers": {
    "sec-form-8k": {
      "type": "http",
      "url": "https://mcp.apify.com/?actors=vimplement/sec-form-8k-material-events-api",
      "headers": {
        "Authorization": "Bearer YOUR_APIFY_TOKEN"
      }
    }
  }
}
```

- **n8n Synchronous Endpoint:** `POST https://api.apify.com/v2/acts/vimplement~sec-form-8k-material-events-api/run-sync-get-dataset-items`

## What This Actor Extracts

- **Official SEC EDGAR EFTS (`efts.sec.gov`):** Queries live Form 8-K filings with SEC-compliant `User-Agent`, polite rate pacing, and automatic retry/backoff — zero proxies, zero API keys, zero browser overhead.
- **Exact SEC 8-K Item Code Filtering (`itemCodes`):** Target mandatory **Item 1.05** cybersecurity breach disclosures, **Item 5.02** CEO/CFO departures & board appointments, **Item 1.01 / 2.01** M&A deals and material contracts, **Item 2.02** earnings releases, **Item 1.03** Chapter 11 bankruptcies, **Item 4.02** financial restatements, or **Item 3.01** delisting notices with zero false positives.
- **Structured Normalization:** Extracts `ticker`, `companyName`, `cik`, `formType`, `filingDate`, `periodOfReport`, `items`, human-readable `itemLabels`, normalized `eventCategories` (`cyber_incident`, `ma_deal`, `leadership_change`, `earnings`, `bankruptcy`, `restatement`, `delisting`), `stateOfIncorp`, `sic`, and direct `secFilingUrl` links to the official EDGAR archive document.
- **Amendment Control (`includeAmendments`):** Excludes noisy `8-K/A` amendments by default (`false`), or enables them when full amendment history is required.
- **Cross-Run Delta Monitoring (`onlyNew: true`):** Persists seen `accessionNumber` values in a named Apify Key-Value Store (`sec-form-8k-seen`) so scheduled hourly/daily alerts emit and bill **only brand-new filings**.

## High-Signal SEC Form 8-K Item Reference

| Item Code | Official SEC Description | Event Category |
| --- | --- | --- |
| `1.05` | Material Cybersecurity Incidents | `cyber_incident` |
| `5.02` | Departure/Election of Directors or Principal Officers | `leadership_change` |
| `1.01` | Entry into Material Definitive Agreement | `ma_deal` |
| `2.01` | Completion of Acquisition or Disposition of Assets | `ma_deal` |
| `5.01` | Changes in Control of Registrant | `ma_deal` |
| `2.02` | Results of Operations and Financial Condition | `earnings` |
| `1.03` | Bankruptcy or Receivership | `bankruptcy` |
| `4.02` | Non-Reliance on Previously Issued Financial Statements | `restatement` |
| `3.01` | Notice of Delisting | `delisting` |
| `2.05` / `2.06` | Exit/Disposal Activities & Material Impairments | `impairment_restructuring` |

## Transparent Pay-Per-Event Pricing

- **Actor start (`apify-actor-start`):** `$0.001`
- **Per extracted Form 8-K filing (`filing`):** `$0.006` (`$6` per `1,000` filings — filtered-out rows and previously seen `onlyNew` filings are free).

## Example Input

```json
{
  "query": "",
  "itemCodes": ["1.05"],
  "daysBack": 180,
  "includeAmendments": false,
  "maxFilings": 20,
  "onlyNew": false,
  "kvStoreName": "sec-form-8k-seen"
}
```

## Example Output Item

```json
{
  "accessionNumber": "0001104659-26-135614",
  "cik": "0000315709",
  "companyName": "INTERNATIONAL BANCSHARES CORP",
  "ticker": "IBOC",
  "formType": "8-K",
  "filingDate": "2026-12-08",
  "periodOfReport": "2026-12-02",
  "items": ["1.05"],
  "itemLabels": ["Material Cybersecurity Incidents"],
  "eventCategories": ["cyber_incident"],
  "secFilingUrl": "https://www.sec.gov/Archives/edgar/data/315709/000110465926135614/iboc-20261202x8k.htm",
  "fileDescription": "8-K",
  "stateOfIncorp": "TX",
  "sic": "6022",
  "fetchedAt": "2026-12-14T17:30:00Z"
}
```

## Quickstart: Python

```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")
run = client.actor("vimplement/sec-form-8k-material-events-api").call(
    run_input={
        "itemCodes": ["1.05"],
        "daysBack": 180,
        "maxFilings": 20,
    }
)
for row in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(f"{row['filingDate']} | {row['ticker']} | {row['companyName']} | {row['items']} | {row['secFilingUrl']}")
```

## Quickstart: n8n Real-Time Cyber Breach & CEO Departure Alerts

1. Add the **Apify -> Run Actor and Get Dataset Items** node (or `POST https://api.apify.com/v2/acts/vimplement~sec-form-8k-material-events-api/run-sync-get-dataset-items?token=YOUR_TOKEN`).
2. Set `itemCodes: ["1.05"]` (or `["5.02"]` for CEO departures, `["1.01", "2.01"]` for M&A deals), `daysBack: 7`, and `onlyNew: true` on an hourly Schedule Trigger.
3. Route returned JSON rows straight to Slack, Microsoft Teams, Telegram, HubSpot, or your trading webhook with zero duplicate alerts.

---

## Official Global MCP Registry & Interactive Setup Hubs

Connect this Actor alongside all **22 Live APIs** in seconds:

- **Official Global MCP Registry (`v1.22.0`):** [`io.github.bergvictor/vimplement-mcp-toolkit`](https://registry.modelcontextprotocol.io/v0/servers?search=vimplement) — live listing in the official Model Context Protocol Registry.
- **Interactive MCP Config Generator:** [vimplement-tools.pages.dev/mcp-server/](https://vimplement-tools.pages.dev/mcp-server/) — 1-click copy configs for Claude Desktop, Claude Code, Cursor, VS Code, Windsurf, and n8n.
- **22 Free MIT n8n Workflows:** [vimplement-tools.pages.dev/n8n-templates/](https://vimplement-tools.pages.dev/n8n-templates/) — 1-click copy or download ready-to-import JSON templates for financial monitoring, security alerts, and compliance (also on [GitHub](https://github.com/bergvictor/vimplement-mcp-toolkit)).
- **22 Free Live Browser Tools:** [vimplement-tools.pages.dev](https://vimplement-tools.pages.dev) — instant no-signup lookups right in your browser, including our [Free SEC 8-K Live Checker](https://vimplement-tools.pages.dev/sec-8k-events/).
- **22 Live Zero-Proxy Apify APIs:** [apify.com/vimplement](https://apify.com/vimplement) — CISA KEV & NVD CVE (`$4/1k`), SEC Form 4 Insider Trading (`$6/1k`), SEC Form 13F Hedge Fund Holdings (`$6/1k`), SEC Form D Startup Funding (`$8/1k`), Federal Register Rules (`$5/1k`), OpenFDA Drug Shortages (`$5/1k`), and more.
- **Done-For-You 48h Pipeline Setup (`$299` flat):** [Book a custom SEC 8-K cyber-breach, M&A, or CEO-change alert pipeline wired into Slack, CRM, or n8n](https://vimplement-tools.pages.dev/dfy-setup/) — live in 48 hours, fixed price, no retainers.
