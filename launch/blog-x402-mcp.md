---
title: Paying for MCP tools per call with x402
tags: mcp, ai, agents, web3
canonical_url: https://x402-markdown-scraper.onrender.com
---

# Paying for MCP tools per call with x402

Agents are good at deciding *which* web page to read. They are bad at signing up for things. Every scraping API I tried for a research agent wanted an account, a monthly plan, and an API key I had to copy into every environment, for an agent that reads maybe fifty pages a week.

So I built the opposite: a small service that turns URLs and PDFs into clean Markdown and charges **per request**, in USDC on Base, with no account at all. This post covers how it works over plain HTTP and inside an MCP server.

## The price list

| Tool | What it returns | Price |
|---|---|---|
| Scrape | Page → stripped Markdown | $0.01 |
| Summary | 3 bullets + Markdown | $0.02 |
| Metadata | Open Graph, JSON-LD, author, date, word count | $0.01 |
| Parse PDF | PDF URL → structured Markdown | $0.05 |
| Deep crawl | Same-host crawl, depth 1–3, as a document map | $0.15 |

## HTTP 402, finally used

[x402](https://www.x402.org/) gives the old `402 Payment Required` status a real protocol:

1. The agent calls `GET /v1/scrape?url=…` with no payment.
2. The server answers **402** with a `PAYMENT-REQUIRED` header: price, asset (USDC), network (Base), and who gets paid.
3. The agent signs an EIP-3009 `TransferWithAuthorization` for exactly that amount. It's a signature, not a transaction, so the agent needs no ETH for gas.
4. It retries with the signature in `PAYMENT-SIGNATURE`. A facilitator verifies it, the handler runs, and the transfer settles on Base. The receipt comes back in `PAYMENT-RESPONSE`.

In Python the client hides all of that:

```python
import asyncio
from x402_scraper import ScraperClient  # pip install x402-scraper

async def main():
    async with ScraperClient() as client:  # reads EVM_PRIVATE_KEY
        page = await client.scrape("https://example.com")
        print(page["markdown"])

asyncio.run(main())
```

Give it a dedicated wallet with a few dollars of USDC on Base, not your main one.

## Same thing, inside MCP

The service also runs a Streamable HTTP MCP server at `https://x402-markdown-scraper.onrender.com/mcp` with five tools: `scrape_md`, `page_summary`, `page_metadata`, `doc_pdf`, `site_crawl`.

`initialize` and `tools/list` are free, so any MCP client can discover the tools and their prices. `tools/call` follows x402's MCP transport:

- **Unpaid call** → a normal tool result with `isError: true` and the `PaymentRequired` object in `structuredContent`.
- **Paid call** → the signed payload goes in `params._meta["x402/payment"]`; the result carries the receipt in `_meta["x402/payment-response"]`.
- **Failed fetch** (404, timeout, blocked host) → `isError`, and the payment is **not** settled. You don't pay for errors.

The honest limitation: today's popular clients (Claude Desktop, Cursor) don't sign x402 payments, so they get the payment request back instead of a result. Paying from MCP currently means an x402-aware client, such as the one in the `x402` Python SDK. I expect that to change as wallets and agent runtimes add payment approval UX, and the server side is ready for it.

## Why the expensive SKUs exist

Most traffic will be $0.01 scrapes, but the interesting workflows are research ones:

- Crawl an investor-relations site to find the filings ($0.15).
- Parse the three most recent reports to Markdown ($0.05 each).
- Summarise the latest press releases ($0.02 each).

That's a full company brief for under fifty cents, with nothing to sign up for or cancel.

## Try it

- In your browser, with MetaMask, Coinbase Wallet, Rabby, or WalletConnect: https://x402-markdown-scraper.onrender.com/#playground
- Python: `pip install x402-scraper`
- MCP: `https://x402-markdown-scraper.onrender.com/mcp`
- For agents: https://x402-markdown-scraper.onrender.com/llms.txt

It won't get past logins or heavy bot protection, and it refuses private and internal addresses. If a public page comes back badly, I'd like to see the URL.
