# Launch posting guide

Work top to bottom, one day at a time. Each block says **where** to paste and **what** to paste. Answer every reply within a few hours of posting.

---

## Day 1: Groundwork (about 30 minutes)

1. **Revoke the old PyPI token**: pypi.org → Account settings → API tokens → delete the token pasted in chat.
2. **Merge PRs**: #6 (scanner hint) and #7 (README "Use it" section) on GitHub.
3. **X bio**: add `https://x402-markdown-scraper.onrender.com/#playground`.
4. **Directories**: submit the MCP URL `https://x402-markdown-scraper.onrender.com/mcp`.
   - Smithery: https://smithery.ai/new → add an external/remote server → paste the URL, no config parameters.
   - PulseMCP: https://www.pulsemcp.com/submit
   - Use this text in every directory form:

```text
Name: x402 Web Markdown Scraper
MCP endpoint: https://x402-markdown-scraper.onrender.com/mcp (Streamable HTTP)
Description: Turn any URL or PDF into clean Markdown for LLMs. Pay per call in USDC on Base via x402: no account, no API key. Scrape $0.01, Summary $0.02, Metadata $0.01, Parse PDF $0.05, Deep Crawl $0.15.
Homepage: https://x402-markdown-scraper.onrender.com
Docs / agents: https://x402-markdown-scraper.onrender.com/llms.txt
OpenAPI: https://x402-markdown-scraper.onrender.com/openapi.json
Python: pip install x402-scraper
Source: https://github.com/jacksonfletcher108/x402-markdown-scraper
```

---

## Day 2: Reddit r/mcp

**Where:** https://www.reddit.com/r/mcp/submit → Text post. Read the sidebar rules first.

**Title:**
```text
Remote MCP server with pay-per-call tools: x402 payments over _meta (Streamable HTTP)
```

**Body** (switch the editor to Markdown mode):
```markdown
I put a Streamable HTTP MCP server at `https://x402-markdown-scraper.onrender.com/mcp`. It exposes five tools (`scrape_md`, `page_summary`, `page_metadata`, `doc_pdf`, `site_crawl`) that turn URLs and PDFs into Markdown.

What's different: each `tools/call` is paid using x402's MCP transport. An unpaid call returns `isError: true` with a `PaymentRequired` object in `structuredContent` (price, USDC asset, payee on Base). The client signs an EIP-3009 transfer and retries with it in `params._meta["x402/payment"]`. The receipt comes back in `result._meta["x402/payment-response"]`. If the scrape fails, the payment isn't settled.

**What works today:** any MCP client can connect, run `initialize` and `tools/list`, and read prices.
**What doesn't (yet):** Claude Desktop and Cursor don't sign x402 payments, so their `tools/call` gets back the payment request. To pay, use an x402-aware client: the `x402` Python SDK's MCP client, or `pip install x402-scraper` for plain HTTP.

I'm curious whether others are trying per-call payments in MCP, and what client UX you'd want for approving them.
```

---

## Day 3: X thread, then LinkedIn

**X**, morning (US Eastern): https://x.com/compose/post. Post tweet 1, then reply to it with each of tweets 2–5. Attach a short screen recording of a playground run to tweet 1 if you can.

```text
1/ Your agent shouldn't need a credit card, a monthly plan and an API key just to read 40 web pages.

We built a scraper it pays per request. $0.01 a page. No account. 🧵
```
```text
2/ How it works: HTTP 402. The agent asks → the server replies "this costs $0.01 USDC" → the agent signs from its own wallet on Base → it gets clean Markdown. One round trip, no signup.
```
```text
3/ Five tools: scrape $0.01 · summary $0.02 · metadata $0.01 · PDF → Markdown $0.05 · site crawl $0.15
```
```text
4/ pip install x402-scraper, or point an MCP client at /mcp. Try it from a browser wallet: https://x402-markdown-scraper.onrender.com/#playground
```
```text
5/ Built on x402 + USDC on Base. Feedback and broken URLs welcome 👇
```

**LinkedIn**, midday: https://www.linkedin.com/feed/ → Start a post.

```text
Most scraping APIs are priced for teams, not agents. A research agent that reads 50 pages a week still needs an account, a subscription and a key to rotate.

We took a different approach with x402 Web Markdown Scraper: the agent pays per request, in USDC on Base, using the HTTP 402 "Payment Required" standard. No signup, no API keys, no monthly minimum.

• $0.01: any web page to clean Markdown for an LLM
• $0.05: PDF to structured Markdown (filings, papers, reports)
• $0.15: crawl a site up to three levels deep

Python: pip install x402-scraper
Try it in your browser: https://x402-markdown-scraper.onrender.com/#playground

If you're building agents that read the web, I'd value your feedback on output quality.
```

---

## Day 4: Reddit r/LangChain + first 5 DMs

**Where:** https://www.reddit.com/r/LangChain/submit → Text post (Markdown mode). Add any good questions from Day 2 to the caveats.

**Title:**
```text
I built a pay-per-call web → Markdown tool for agents (no API key, $0.01 per page in USDC)
```

**Body:**
````markdown
I kept hitting the same wall building research agents: every scraping API wants an account, a monthly plan, and a key I have to rotate and stash in every environment. For an agent that scrapes 40 pages a week, that's a lot of setup for very little usage.

So I built a small service that uses **x402**, an HTTP 402 payment standard. Your agent calls the endpoint, gets a `402 Payment Required` with a price, signs a USDC payment on Base from its own wallet, and retries. No signup, no API key, no subscription. You pay per request:

| Tool | Price |
|---|---|
| Page → clean Markdown | $0.01 |
| 3-bullet summary + Markdown | $0.02 |
| Metadata (Open Graph, JSON-LD, author, date) | $0.01 |
| PDF URL → structured Markdown | $0.05 |
| Same-site crawl, depth 1–3 | $0.15 |

LangChain tool in 4 lines:

```python
from langchain_core.tools import StructuredTool
from x402_scraper import ScraperClient
client = ScraperClient()  # signs USDC on Base with EVM_PRIVATE_KEY
scrape = StructuredTool.from_function(coroutine=client.scrape, name="scrape_url", description="Fetch any URL as clean Markdown ($0.01 USDC on Base).")
```

`pip install x402-scraper`. You need a Base wallet with a few cents of USDC; no ETH needed for gas. If you don't want to wire anything up, you can try every tool from a browser wallet at https://x402-markdown-scraper.onrender.com/#playground.

Honest caveats: it's a single service on Render, it blocks private and internal IPs, and it won't get past logins or heavy bot protection. I'd love feedback on output quality compared with what you use now.
````

**DMs** (5 people, on X or Discord): people whose public repos or hackathon projects build agents that read web pages or PDFs. Personalise the first sentence every time.

```text
Hey {name}, I saw {their project/hackathon build} and noticed it reads web pages and PDFs for its agents. I run a pay-per-call scraper (Markdown $0.01, PDFs $0.05, site crawl $0.15, paid in USDC on Base via x402, so there's no API key or signup), and I'd be glad to wire it into {project} as a LangChain or LlamaIndex tool or an MCP server. Want me to open a PR or send a short setup guide?
```

---

## Day 5: Blog post

**Where:** https://dev.to/new. Paste the whole of `launch/blog-x402-mcp.md` (the front matter at the top sets title and tags). Publish, then share the link on X as a reply to your Day 3 thread and on LinkedIn.

---

## Day 6: Reddit r/LocalLLaMA + Discord + 5 more DMs

**Where:** https://www.reddit.com/r/LocalLLaMA/submit → Text post. This subreddit is the most sensitive to self-promotion and crypto. Lead with the RAG problem and reply to everything.

**Title:**
```text
Clean Markdown for local-model RAG, paid per page instead of per month
```

**Body:**
````markdown
Local stack, but you still need web pages and PDFs in clean Markdown for context. I built a small service that strips pages and PDFs to Markdown and charges per call: $0.01 per page, $0.05 per PDF, $0.15 for a same-site crawl. Payment is USDC on Base via HTTP 402 (x402): no account and no key, your script pays from a wallet.

```python
import asyncio
from x402_scraper import ScraperClient
md = asyncio.run(ScraperClient().scrape("https://example.com"))["markdown"]
```

You can try it without code from a browser wallet: https://x402-markdown-scraper.onrender.com/#playground. Feedback welcome, especially on Markdown quality for long articles and multi-column PDFs.
````

**Discord:** join the x402, Base and LangChain servers. Answer questions in their help or showcase channels, and mention the tool only where it's relevant. Send 5 more DMs to hackathon builders using the Day 4 template.

---

## Day 7: Review

- **Payments:** open https://basescan.org/address/0xf84EF3669eA39b87D4a850B4510f7aCBAC19be5f#tokentxns and count USDC transfers in by amount. 0.01 = scrape or metadata, 0.02 = summary, 0.05 = PDF, 0.15 = crawl. Ignore your own test payments.
- **Downloads:** https://pypistats.org/packages/x402-scraper
- **Channels:** note which posts got replies, upvotes and DMs back.
- Reply to every open thread, then plan week 2 around the channel that drove paid calls.
