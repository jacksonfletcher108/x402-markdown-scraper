"""Live $0.01 Exact USDC smoke test against production.

Loads TEST_PAYER_PRIVATE_KEY from `.env` (never printed). Signs an x402 v2
Exact authorization on Base mainnet and prints every HTTP hop plus the
PAYMENT-RESPONSE transaction hash.

    python scripts/test_live_payment.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "client" / "src"))

from app.compat import install_optional_stubs

install_optional_stubs()

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

import httpx
from eth_account import Account
from x402 import x402Client
from x402.http.clients import x402HttpxClient
from x402.http.utils import decode_payment_required_header, decode_payment_response_header
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client

BASE_URL = os.environ.get("PUBLIC_URL", "https://x402-markdown-scraper.onrender.com").rstrip("/")
SKU_PATH = "/v1/scrape"
SAMPLE_URL = os.environ.get("SMOKE_URL", "https://example.com")
BASE_NETWORK = "eip155:8453"
BASE_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
CLIENT_TIMEOUT = 120.0


def _print_headers(label: str, headers) -> None:
    print(f"  {label} headers:")
    for key, value in headers.items():
        shown = value if len(value) <= 160 else value[:160] + "…"
        print(f"    {key}: {shown}")


async def _log_request(request: httpx.Request) -> None:
    print(f"\n>>> {request.method} {request.url}")
    _print_headers("request", request.headers)


async def _log_response(response: httpx.Response) -> None:
    await response.aread()
    print(f"<<< {response.status_code} {response.reason_phrase}")
    _print_headers("response", response.headers)
    body = response.text
    if len(body) > 800:
        body = body[:800] + "…"
    print(f"  body: {body}")


async def main() -> int:
    key = (os.environ.get("TEST_PAYER_PRIVATE_KEY") or os.environ.get("EVM_PRIVATE_KEY") or "").strip()
    if not key:
        print("Set TEST_PAYER_PRIVATE_KEY in .env (a Base wallet with a few cents of USDC).", file=sys.stderr)
        return 2

    account = Account.from_key(key)
    print(f"Payer (derived, not the key): {account.address}")
    print(f"Target: {BASE_URL}{SKU_PATH}  network={BASE_NETWORK}  asset={BASE_USDC}")

    timeout = httpx.Timeout(CLIENT_TIMEOUT)
    hooks = {"request": [_log_request], "response": [_log_response]}

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=timeout, event_hooks=hooks) as raw:
        probe = await raw.get(SKU_PATH, params={"url": SAMPLE_URL})
        if probe.status_code != 402:
            print(f"Expected unpaid 402, got {probe.status_code}", file=sys.stderr)
            return 1
        header = probe.headers.get("payment-required") or probe.headers.get("PAYMENT-REQUIRED")
        if not header:
            print("Missing PAYMENT-REQUIRED", file=sys.stderr)
            return 1
        challenge = decode_payment_required_header(header)
        accepts = getattr(challenge, "accepts", None) or (challenge.get("accepts") if isinstance(challenge, dict) else [])
        option = next(
            (
                item
                for item in accepts
                if str(getattr(item, "network", None) or (item.get("network") if isinstance(item, dict) else ""))
                == BASE_NETWORK
            ),
            None,
        )
        if option is None:
            print("No eip155:8453 option in PAYMENT-REQUIRED", file=sys.stderr)
            return 1
        asset = getattr(option, "asset", None) or (option.get("asset") if isinstance(option, dict) else "")
        if str(asset).lower() != BASE_USDC.lower():
            print(f"Asset mismatch: {asset} vs {BASE_USDC}", file=sys.stderr)
            return 1
        print(
            json.dumps(
                {
                    "amount": getattr(option, "amount", None) or (option.get("amount") if isinstance(option, dict) else None),
                    "payTo": getattr(option, "pay_to", None) or (option.get("payTo") if isinstance(option, dict) else None),
                    "network": BASE_NETWORK,
                    "asset": asset,
                },
                indent=2,
            )
        )

    payer = x402Client()
    register_exact_evm_client(payer, EthAccountSigner(account))
    async with x402HttpxClient(
        payer,
        base_url=BASE_URL,
        timeout=timeout,
        headers={"Accept": "application/json"},
        event_hooks=hooks,
    ) as paid:
        response = await paid.get(SKU_PATH, params={"url": SAMPLE_URL})

    if response.status_code != 200:
        print(f"Paid request failed: HTTP {response.status_code}", file=sys.stderr)
        return 1
    receipt_header = response.headers.get("payment-response") or response.headers.get("PAYMENT-RESPONSE")
    if not receipt_header:
        print("Missing PAYMENT-RESPONSE", file=sys.stderr)
        return 1
    receipt = decode_payment_response_header(receipt_header)
    tx = getattr(receipt, "transaction", None) or (receipt.get("transaction") if isinstance(receipt, dict) else None)
    if not tx:
        print(f"No transaction on receipt: {receipt}", file=sys.stderr)
        return 1
    print(f"\nBase transaction hash: {tx}")
    print(f"Explorer: https://basescan.org/tx/{tx}")
    sku = (response.json() or {}).get("sku")
    print(f"SKU: {sku}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
