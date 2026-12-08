# Awesome-list submissions

`x402-scraper` on PyPI is an **HTTP client** for the hosted shop, not a local stdio MCP server. Do **not** PR [punkpeye/awesome-mcp-servers](https://github.com/punkpeye/awesome-mcp-servers) (self-hosted/local only). Submit the live Streamable HTTP URL to **awesome-remote-mcp-servers** and the product to **awesome-x402**.

This repo ships an MIT `LICENSE`. Fork each list, add the entry in **alphabetical order** within the section, and open the PR from your GitHub account.

## Pre-PR checklist

1. **Star** [punkpeye/awesome-remote-mcp-servers](https://github.com/punkpeye/awesome-remote-mcp-servers) on GitHub before opening the PR (their CI/contributing notes expect it).
2. **Register** `https://x402-markdown-scraper.onrender.com/mcp` at [glama.ai/mcp/connectors](https://glama.ai/mcp/connectors) and copy the connector id.
3. **Put the Glama connector badge** on the PR line (see the template below; replace `GLAMA_ID`).
4. **Verify 🔓** — `initialize` and `tools/list` on `POST /mcp` succeed with **no auth**. `tools/call` is paid via x402 and is not required for the unlocked-emoji check. Confirm with:

```powershell
python -c "import json,httpx; u='https://x402-markdown-scraper.onrender.com/mcp'; h={'Accept':'application/json, text/event-stream','Content-Type':'application/json'};
print(httpx.post(u,headers=h,json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'check','version':'0'}}}).status_code);
print(httpx.post(u,headers=h,json={'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}}).status_code)"
```

Both should print `200`. In every entry, Open Graph is `/v1/extract-metadata` ($0.01), not a shorter alias.

---

## 1. punkpeye/awesome-remote-mcp-servers

- Repo: https://github.com/punkpeye/awesome-remote-mcp-servers
- File: `README.md` → section **🔎 Search & Data Extraction** (alphabetical, under "x").

**Entry** (replace `GLAMA_ID` after Glama registration):

```markdown
- [x402 Web Markdown Scraper](https://x402-markdown-scraper.onrender.com) `https://x402-markdown-scraper.onrender.com/mcp`
  [![x402 Web Markdown Scraper MCP connector](https://glama.ai/mcp/connectors/GLAMA_ID/badges/score.svg)](https://glama.ai/mcp/connectors/GLAMA_ID)
  🔓 - Turn any URL or PDF into clean Markdown for LLMs: scrape, summarize, Open Graph extract, PDF parse, and same-site crawl. Pay per call in USDC on Base via x402 (from $0.01); no account or API key.
```

**PR title:**

```text
Add x402 Web Markdown Scraper (Search & Data Extraction)
```

**PR body:**

```markdown
Adds **x402 Web Markdown Scraper**, a remote Streamable HTTP MCP server at `https://x402-markdown-scraper.onrender.com/mcp`.

- Tools: `scrape_md` ($0.01), `page_summary` ($0.02), `page_metadata` ($0.01), `doc_pdf` ($0.05), `site_crawl` ($0.15).
- Auth: none. `initialize` and `tools/list` are free (🔓); `tools/call` is paid per call with x402 (USDC on Base) via `params._meta["x402/payment"]`. Failed fetches are not charged.
- Source: https://github.com/jacksonfletcher108/x402-markdown-scraper
- Docs for agents: https://x402-markdown-scraper.onrender.com/llms-full.txt
```

---

## 2. xpaysh/awesome-x402

- Repo: https://github.com/xpaysh/awesome-x402
- File: `README.md` → **🤖 AI Agent Integration → Model Context Protocol (MCP)** (alphabetical, under "x").
- Optional second line in **🌟 Ecosystem Projects → Data & Social APIs**.

**Entry (MCP section):**

```markdown
- [x402 Web Markdown Scraper](https://github.com/jacksonfletcher108/x402-markdown-scraper) - Remote MCP server (`POST https://x402-markdown-scraper.onrender.com/mcp`) and REST API that turns any URL or PDF into clean Markdown for LLM context. `tools/call` is x402 pay-per-call in USDC on Base via `_meta["x402/payment"]`: scrape $0.01, summary $0.02, extract-metadata $0.01, PDF parse $0.05, same-site crawl $0.15. Failed fetches are not settled. Python client `pip install x402-scraper`; browser playground with MetaMask/WalletConnect.
```

**Entry (Data & Social APIs, optional):**

```markdown
- [x402 Web Markdown Scraper](https://x402-markdown-scraper.onrender.com) - Web and PDF to Markdown API for agents with x402 `exact` payments on Base (EIP-3009): `GET /v1/scrape` $0.01, `/v1/extract-metadata` $0.01, `/v1/parse-pdf` $0.05, `/v1/deep-crawl` $0.15. Discovery: `/.well-known/x402.txt`, `/.well-known/agent-card.json`, `/llms.txt`, `/openapi.json`.
```

**PR title:**

```text
Add x402 Web Markdown Scraper (MCP + REST, Base USDC)
```

**PR body:**

```markdown
Adds **x402 Web Markdown Scraper**, a production x402 service on Base mainnet.

- REST: `/v1/scrape` $0.01, `/v1/summary` $0.02, `/v1/extract-metadata` $0.01, `/v1/parse-pdf` $0.05, `/v1/deep-crawl` $0.15. x402 v2 `exact` scheme, USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`.
- MCP: Streamable HTTP at `https://x402-markdown-scraper.onrender.com/mcp`, paid via x402's MCP transport (`_meta["x402/payment"]`, receipt in `_meta["x402/payment-response"]`).
- Python client on PyPI: `x402-scraper`.
- Full agent reference: https://x402-markdown-scraper.onrender.com/llms-full.txt
- Source: https://github.com/jacksonfletcher108/x402-markdown-scraper
```

---

## Other zero-login places to list

| Where | What to submit |
|---|---|
| https://glama.ai/mcp/connectors | Register the `/mcp` URL; enables the badge above |
| https://mcp.so | Submit form: name, `/mcp` URL, repo |
| https://www.pulsemcp.com/submit | Repo + MCP URL |
| https://smithery.ai/new | Remote server URL, no config parameters |
| https://registry.modelcontextprotocol.io | Official MCP registry (publish with the `mcp-publisher` CLI and a `server.json`) |
| x402 Bazaar | Already automatic: every 402 challenge carries the `bazaar` discovery extension, so facilitators that index Bazaar can list the SKUs |
