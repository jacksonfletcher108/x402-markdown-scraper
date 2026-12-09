import asyncio
import logging
import os
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp
from x402.extensions.bazaar import bazaar_resource_server_extension
from x402.http import FacilitatorConfig, HTTPFacilitatorClient, PaymentOption
from x402.http.middleware.fastapi import PaymentMiddlewareASGI, payment_middleware
from x402.http.types import PaywallConfig, RouteConfig, RoutesConfig
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.server import x402ResourceServer

from app.catalog import PRODUCTS, Product, bazaar_extension
from app.config import MAINNET, PAYMENT_MAX_TIMEOUT_SECONDS, SEPOLIA, SOLANA, Settings, is_usable_pay_to
from app.x402_log import last_facilitator, settlement_failed_json

log = logging.getLogger("x402.shop")


class TracingHTTPFacilitatorClient(HTTPFacilitatorClient):
    """Same facilitator client, with HTTP status/error recorded for funnel logs."""

    async def _verify_http(self, version: int, payload_dict: dict[str, Any], requirements_dict: dict[str, Any]):
        return await self._traced_post("verify", version, payload_dict, requirements_dict)

    async def _settle_http(self, version: int, payload_dict: dict[str, Any], requirements_dict: dict[str, Any]):
        return await self._traced_post("settle", version, payload_dict, requirements_dict)

    async def _traced_post(self, op: str, version: int, payload_dict: dict[str, Any], requirements_dict: dict[str, Any]):
        from x402.http.facilitator_client import (
            SettleResponse,
            VerifyResponse,
            _attach_extension_responses,
            _parse_facilitator_response,
        )

        model = VerifyResponse if op == "verify" else SettleResponse
        client = self._get_async_client()
        request_body = self._build_request_body(version, payload_dict, requirements_dict)
        url = f"{self._url}/{op}"
        try:
            response = await client.post(url, headers=self._get_verify_headers() if op == "verify" else self._get_settle_headers(), json=request_body)
        except Exception as exc:
            last_facilitator.set(
                {"op": op, "status": None, "error": str(exc), "error_reason": type(exc).__name__}
            )
            log.exception("SETTLEMENT_RESULT op=%s facilitator_status=None error=%s", op, exc)
            raise
        excerpt = (response.text or "")[:400]
        last_facilitator.set(
            {
                "op": op,
                "status": response.status_code,
                "error": excerpt if response.status_code != 200 else "",
                "error_reason": f"http_{response.status_code}" if response.status_code != 200 else "",
            }
        )
        if response.status_code != 200:
            log.warning(
                "SETTLEMENT_RESULT op=%s facilitator_status=%s error=%s",
                op,
                response.status_code,
                excerpt,
            )
            raise ValueError(f"Facilitator {op} failed ({response.status_code}): {excerpt}")
        parsed = _parse_facilitator_response(response, model, op)
        if op == "settle":
            tx = getattr(parsed, "transaction", None)
            last_facilitator.set(
                {
                    "op": op,
                    "status": response.status_code,
                    "error": "" if getattr(parsed, "success", True) else (getattr(parsed, "error_message", None) or getattr(parsed, "error_reason", None) or ""),
                    "error_reason": getattr(parsed, "error_reason", None) or "",
                    "transaction": tx,
                }
            )
        return _attach_extension_responses(parsed, response)


class DeferredPaymentMiddlewareASGI(PaymentMiddlewareASGI):
    """Do not block process start (or /health) on facilitator /supported.

    x402's payment_middleware only lazy-initializes when sync_facilitator_on_start
    is True, so with it False nothing ever calls initialize() and every paid route
    returns 500 "Server not initialized". We initialize here instead: once, under a
    lock, off the event loop (initialize() uses a blocking HTTP client), and only on
    a paid path. A failed init is not cached, so the next paid request retries.
    """

    def __init__(
        self,
        app: ASGIApp,
        routes: RoutesConfig,
        server: x402ResourceServer,
        paywall_config: PaywallConfig | None = None,
        paywall_provider=None,
    ) -> None:
        BaseHTTPMiddleware.__init__(self, app)
        self._server = server
        self._init_lock = asyncio.Lock()
        self._paid_paths = tuple(sorted({key.split(" ", 1)[-1] for key in routes}))
        self._middleware = payment_middleware(
            routes,
            server,
            paywall_config,
            paywall_provider,
            sync_facilitator_on_start=False,
        )

    def _is_paid(self, path: str) -> bool:
        return any(path == p or path.startswith(p.rstrip("/") + "/") for p in self._paid_paths)

    async def dispatch(self, request: Request, call_next) -> Response:
        if self._is_paid(request.url.path) and not getattr(self._server, "_initialized", False):
            async with self._init_lock:
                if not getattr(self._server, "_initialized", False):
                    try:
                        await asyncio.to_thread(self._server.initialize)
                        log.info("FACILITATOR_INIT ok")
                    except Exception as exc:
                        log.exception("FACILITATOR_INIT failed error=%s", exc)
                        return JSONResponse(
                            {
                                "error": "Payment facilitator unreachable; retry shortly",
                                "error_reason": type(exc).__name__,
                                "stage": "init",
                            },
                            status_code=503,
                            headers={"Retry-After": "10"},
                        )
        return await self._middleware(request, call_next)


def payment_options(settings: Settings, price: str) -> list[PaymentOption]:
    options: list[PaymentOption] = []
    for network in settings.networks():
        pay_to = settings.pay_to_for(network)
        if str(network).startswith("solana:") and not settings.solana_enabled():
            continue
        if str(network).startswith("eip155:") and not (
            is_usable_pay_to(pay_to) or network == SEPOLIA
        ):
            continue
        options.append(
            PaymentOption(
                scheme="exact",
                pay_to=pay_to,
                price=price,
                network=network,
                max_timeout_seconds=PAYMENT_MAX_TIMEOUT_SECONDS,
            )
        )
    return options


def route_config(settings: Settings, product: Product, *, body_type: str | None = None) -> RouteConfig:
    return RouteConfig(
        accepts=payment_options(settings, product.price),
        mime_type="application/json",
        description=product.description,
        service_name=product.name[:32],
        tags=list(product.tags)[:5],
        extensions=bazaar_extension(product, body_type=body_type),
        settlement_failed_response_body=settlement_failed_json,
    )


def paid_routes(settings: Settings) -> dict[str, RouteConfig]:
    routes: dict[str, RouteConfig] = {}
    for product in PRODUCTS:
        routes[f"{product.method} {product.path}"] = route_config(settings, product)
        routes[f"POST {product.path}"] = route_config(settings, product, body_type="json")

    scrape = next(product for product in PRODUCTS if product.sku == "scrape.md")
    scrape_config = route_config(settings, scrape)
    routes["GET /scrape"] = scrape_config
    routes["POST /scrape"] = route_config(settings, scrape, body_type="json")
    return routes


def resource_server(settings: Settings) -> x402ResourceServer:
    networks = settings.networks()
    if settings.uses_cdp():
        os.environ["CDP_API_KEY_ID"] = settings.cdp_api_key_id or ""
        os.environ["CDP_API_KEY_SECRET"] = settings.cdp_api_key_secret or ""
        from cdp.x402 import create_facilitator_config

        clients = [TracingHTTPFacilitatorClient(create_facilitator_config())]
    else:
        urls: list[str] = []
        if MAINNET in networks or SOLANA in networks:
            urls.append(settings.facilitator_url)
        if SEPOLIA in networks and settings.sepolia_facilitator_url not in urls:
            urls.append(settings.sepolia_facilitator_url)
        if not urls:
            urls.append(settings.sepolia_facilitator_url)
        timeout = float(settings.facilitator_timeout_seconds)
        clients = [
            TracingHTTPFacilitatorClient(FacilitatorConfig(url=url, timeout=timeout)) for url in urls
        ]

    server = x402ResourceServer(clients)
    server.register_extension(bazaar_resource_server_extension)
    evm_scheme = ExactEvmServerScheme()
    svm_scheme = None
    if settings.solana_enabled():
        from x402.mechanisms.svm.exact import ExactSvmServerScheme

        svm_scheme = ExactSvmServerScheme()
    for network in networks:
        if str(network).startswith("solana:"):
            if svm_scheme is not None:
                server.register(network, svm_scheme)
            else:
                log.warning("solana network requested but SOLANA_WALLET_ADDRESS is unset")
        else:
            server.register(network, evm_scheme)
    return server


def paywall_is_testnet(settings: Settings) -> bool:
    return settings.networks() == [SEPOLIA]


def settlement_ready(settings: Settings) -> bool:
    return is_usable_pay_to(settings.pay_to())
