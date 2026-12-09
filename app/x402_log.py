from __future__ import annotations

import json
import logging
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from x402.http.utils import decode_payment_response_header, decode_payment_signature_header
from x402.server import x402ResourceServer

from app.catalog import PRODUCTS
from app.config import MAINNET, checksum_evm, get_settings

log = logging.getLogger("x402.shop")

PAID_PREFIXES = (
    "/v1/scrape",
    "/scrape",
    "/v1/summary",
    "/v1/extract-metadata",
    "/v1/parse-pdf",
    "/v1/deep-crawl",
    "/v1/title",
    "/v1/text",
    "/v1/outline",
    "/v1/links",
)

_SKU_BY_PATH = {product.path: product for product in PRODUCTS}
_SKU_BY_PATH["/scrape"] = _SKU_BY_PATH["/v1/scrape"]

class _FacilitatorSlot:
    """Last facilitator hop (verify or settle) for the current request.

    Starlette's BaseHTTPMiddleware runs the inner app in a child task, and a
    ContextVar.set() in a child task is invisible to the parent. So the outer
    trace middleware opens a mutable box; inner code writes into that shared box.
    """

    def __init__(self) -> None:
        self._var: ContextVar[dict[str, Any] | None] = ContextVar("x402_last_facilitator", default=None)

    def open(self):
        return self._var.set({"value": None})

    def reset(self, token) -> None:
        self._var.reset(token)

    def set(self, value: dict[str, Any] | None) -> None:
        box = self._var.get()
        if box is None:
            self._var.set({"value": value})
        else:
            box["value"] = value

    def get(self) -> dict[str, Any] | None:
        box = self._var.get()
        return box["value"] if box else None


last_facilitator = _FacilitatorSlot()


def is_paid_path(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in PAID_PREFIXES)


def sku_for_path(path: str):
    product = _SKU_BY_PATH.get(path)
    if product is not None:
        return product
    for prefix, item in _SKU_BY_PATH.items():
        if path.startswith(prefix + "/"):
            return item
    return None


def _header_prefix(value: str, length: int = 24) -> str:
    compact = "".join(value.split())
    if len(compact) <= length:
        return compact
    return compact[:length] + "…"


def _payment_header(request: Request) -> tuple[str | None, str | None]:
    for name in ("payment-signature", "PAYMENT-SIGNATURE", "x-payment", "X-PAYMENT"):
        value = request.headers.get(name)
        if value:
            return name, value
    return None, None


def _payer_from_header(raw: str) -> str | None:
    try:
        payload = decode_payment_signature_header(raw)
    except Exception:
        return None
    blob: Any = getattr(payload, "payload", None)
    if isinstance(blob, dict):
        auth = blob.get("authorization") if isinstance(blob.get("authorization"), dict) else blob
        for key in ("from", "payer", "sender"):
            value = auth.get(key) if isinstance(auth, dict) else None
            if isinstance(value, str) and value.startswith("0x"):
                return checksum_evm(value)
    accepted = getattr(payload, "accepted", None)
    extra = getattr(accepted, "extra", None) if accepted is not None else None
    if isinstance(extra, dict) and isinstance(extra.get("from"), str):
        return checksum_evm(extra["from"])
    return None


def _tx_from_response(response: Response) -> str | None:
    raw = response.headers.get("payment-response") or response.headers.get("PAYMENT-RESPONSE")
    if not raw:
        return None
    try:
        receipt = decode_payment_response_header(raw)
    except Exception:
        return None
    tx = getattr(receipt, "transaction", None)
    if isinstance(tx, str) and tx.startswith("0x"):
        return tx
    if isinstance(receipt, dict):
        value = receipt.get("transaction")
        if isinstance(value, str):
            return value
    return None


def _json_body(response: Response) -> dict[str, Any]:
    raw = getattr(response, "body", b"") or b""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {"error": data}


def _x402_headers(response: Response) -> dict[str, str]:
    keep = {
        "payment-required",
        "payment-response",
        "payment-signature",
        "x-payment",
        "x-payment-response",
        "access-control-expose-headers",
        "cache-control",
        "access-control-allow-origin",
    }
    return {key: value for key, value in response.headers.items() if key.lower() in keep}


class X402TraceMiddleware(BaseHTTPMiddleware):
    """Log the three-stage x402 funnel and surface facilitator errors in JSON."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        paid = is_paid_path(path)
        header_name, header_value = _payment_header(request)
        has_sig = "True" if header_value else "False"
        token = last_facilitator.open()
        product = sku_for_path(path)
        settings = get_settings()

        if paid and header_value:
            payer = _payer_from_header(header_value)
            log.info(
                "PAYMENT_HEADER_RECEIVED %s %s header=%s prefix=%s payer=%s",
                request.method,
                path,
                header_name,
                _header_prefix(header_value),
                payer or "undecodable",
            )
        elif paid:
            log.info(
                "x402 request %s %s payment_signature=%s",
                request.method,
                path,
                has_sig,
            )

        try:
            response = await call_next(request)
        except Exception:
            if paid:
                log.exception("SETTLEMENT_RESULT exception %s %s", request.method, path)
            raise
        finally:
            fac = last_facilitator.get()
            last_facilitator.reset(token)

        if not paid:
            return response

        log.info(
            "x402 response %s %s payment_signature=%s status=%s",
            request.method,
            path,
            has_sig,
            response.status_code,
        )

        if response.status_code == 402 and not header_value:
            price = product.price if product else "?"
            log.info(
                "402_CHALLENGE_SENT sku=%s path=%s price=%s network=%s payTo=%s",
                product.sku if product else path,
                path,
                price,
                MAINNET,
                settings.pay_to(),
            )
            log.info("x402 402 PAYMENT-REQUIRED sent for %s %s", request.method, path)
            return response

        tx = _tx_from_response(response)
        if header_value:
            if fac:
                log.info(
                    "SETTLEMENT_RESULT op=%s facilitator_status=%s error=%s tx=%s",
                    fac.get("op"),
                    fac.get("status"),
                    fac.get("error") or fac.get("error_reason") or "",
                    fac.get("transaction") or tx or "",
                )
            elif tx:
                log.info("SETTLEMENT_RESULT op=settle facilitator_status=200 error= tx=%s", tx)
            elif response.status_code >= 400:
                log.warning(
                    "SETTLEMENT_RESULT op=unknown facilitator_status=%s error=%s tx=",
                    response.status_code,
                    _json_body(response).get("error") or "rejected",
                )

            if response.status_code in (400, 402, 502):
                body = _json_body(response)
                if fac:
                    body.setdefault("error", fac.get("error") or "Payment rejected")
                    if fac.get("error_reason"):
                        body.setdefault("error_reason", fac["error_reason"])
                    if fac.get("status") is not None:
                        body.setdefault("facilitator_status", fac["status"])
                    if fac.get("op"):
                        body.setdefault("stage", fac["op"])
                elif not body.get("error"):
                    body["error"] = "Payment rejected"
                    body["stage"] = "verify"
                if body != _json_body(response) or not getattr(response, "body", b""):
                    return JSONResponse(
                        content=body,
                        status_code=response.status_code,
                        headers=_x402_headers(response),
                    )
        return response


def attach_payment_logs(server: x402ResourceServer) -> x402ResourceServer:
    def _before(ctx) -> None:
        requirements = getattr(ctx, "requirements", None) or getattr(ctx, "payment_requirements", None)
        network = getattr(requirements, "network", None) if requirements is not None else None
        log.info("x402 verifying payment network=%s", network)

    def _after(ctx) -> None:
        result = getattr(ctx, "result", None) or getattr(ctx, "verify", None)
        valid = getattr(result, "is_valid", True)
        log.info("x402 payment verified is_valid=%s", valid)
        if valid is False:
            reason = getattr(result, "invalid_reason", None) or getattr(result, "invalid_message", None)
            last_facilitator.set(
                {
                    "op": "verify",
                    "status": 200,
                    "error": str(reason or "invalid payment"),
                    "error_reason": str(reason or "invalid"),
                }
            )

    def _failed(ctx) -> None:
        error = getattr(ctx, "error", None)
        log.warning("x402 payment verify failed: %s", error)
        last_facilitator.set(
            {
                "op": "verify",
                "status": last_facilitator.get() and last_facilitator.get().get("status"),
                "error": str(error),
                "error_reason": type(error).__name__ if error is not None else "verify_failed",
            }
        )

    def _settled(ctx) -> None:
        result = getattr(ctx, "result", None)
        tx = getattr(result, "transaction", None) if result is not None else None
        log.info("x402 payment settled transaction=%s", tx)
        last_facilitator.set(
            {
                "op": "settle",
                "status": 200,
                "error": "",
                "transaction": tx,
            }
        )

    def _settle_failed(ctx) -> None:
        error = getattr(ctx, "error", None)
        log.warning("x402 payment settle failed: %s", error)
        last_facilitator.set(
            {
                "op": "settle",
                "status": last_facilitator.get() and last_facilitator.get().get("status"),
                "error": str(error),
                "error_reason": type(error).__name__ if error is not None else "settle_failed",
            }
        )

    server.on_before_verify(_before)
    server.on_after_verify(_after)
    server.on_verify_failure(_failed)
    server.on_after_settle(_settled)
    server.on_settle_failure(_settle_failed)
    return server


def settlement_failed_json(_context, failure) -> Any:
    from x402.http.types import HTTPResponseBody

    return HTTPResponseBody(
        content_type="application/json",
        body={
            "error": "Settlement failed",
            "error_reason": getattr(failure, "error_reason", None) or "settlement_failed",
            "transaction": getattr(failure, "transaction", None) or "",
            "network": str(getattr(failure, "network", "") or MAINNET),
            "payer": getattr(failure, "payer", None),
        },
    )
