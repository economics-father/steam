"""steam helper functions."""
import json
import re
from decimal import Decimal
from typing import Any

from aiohttp import ClientHttpProxyError, ClientResponseError, ClientSession
from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.utils.helpers import amake_request
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from openbb_steam.models.game_stock_order_book import GameStockOrderBookLevel

_rate_limit_wait = wait_exponential(multiplier=1, min=60, max=600)


def _should_retry(exc: BaseException) -> bool:
    return (
        isinstance(exc, ClientHttpProxyError)
    ) or (
        isinstance(exc, ClientResponseError) and exc.status == 429
    )


def _retry_wait(retry_state: RetryCallState) -> float:
    exc = (
        retry_state.outcome.exception()
        if retry_state.outcome is not None
        else None
    )

    if isinstance(exc, ClientHttpProxyError) and exc.status in {502, 503}:
        return 5.0

    return _rate_limit_wait(retry_state)


query_retry = retry(
    retry=retry_if_exception(_should_retry),
    stop=stop_after_attempt(15),
    wait=_retry_wait,
    reraise=True,
)


async def gen_headers():

    async with ClientSession() as session:
        result =  await session.get(
            "https://headers.scrapeops.io/v1/browser-headers",
            params={
            'api_key': 'c6dbf591-05e5-4431-b8fc-8e6bcb33481c',
            'num_results': 1
             }
        )

        result = (await result.json())['result'][0]
        result['x-valve-request-type'] = 'queryAction'
        return result

@query_retry
async def steam_request(
    url: str, action: str, arguments: list[Any], **kwargs: Any
) -> dict[str, Any]:
    """Send a Steam query action and return its outer data object."""
    request_options = {
        "timeout": 180,
        # "proxy": getenv("STEAM_PROXY_URL") or None,
        "proxy": "http://pxsmmjpz-rotate:6ru1umhwfyfp@p.webshare.io:80/",
        **kwargs,
    }
    headers = await gen_headers()

    request_options.update(
        headers=headers,
        params={"q": action, "qp": json.dumps(arguments)},
        raise_for_status=True,
    )

    response = await amake_request(url, **request_options)
    payload = response.get("data") if isinstance(response, dict) else None
    if not isinstance(payload, dict):
        raise OpenBBError(f"Steam Market {action} response is missing its data object.")
    return payload


STEAM_CURRENCIES = {
    1: "USD",
    2: "GBP",
    3: "EUR",
    4: "CHF",
    5: "RUB",
    6: "PLN",
    7: "BRL",
    8: "JPY",
    9: "NOK",
    10: "IDR",
    11: "MYR",
    12: "PHP",
    13: "SGD",
    14: "THB",
    15: "VND",
    16: "KRW",
    17: "TRY",
    18: "UAH",
    19: "MXN",
    20: "CAD",
    21: "AUD",
}

PRICE_PATTERNS = {
    "USD": r"\$(\d{1,3}(?:,\d{3})+|\d+)\.\d{2}",
    "GBP": r"£(\d{1,3}(?:,\d{3})+|\d+)\.\d{2}",
    "EUR": r"(\d{1,3}(?:\.\d{3})+|\d+),\d{2}\s*€",
    "RUB": r"(\d{1,3}(?: \d{3})+|\d+),\d{2}\s*₽",
}


def parse_steam_price(
    value: str | None,
    currency_id: int | None,
) -> tuple[Decimal | None, str | None]:
    """Parse a Steam catalog price and currency."""

    currency = STEAM_CURRENCIES.get(currency_id)

    if not value or currency is None:
        return None, currency

    value = value.strip()
    value = value.replace("\u00a0", " ")
    value = value.replace("\u202f", " ")

    pattern = PRICE_PATTERNS.get(currency)

    if pattern is None or not re.fullmatch(pattern, value):
        return None, currency

    value = re.sub(r"[^\d.,]", "", value)

    if currency in {"USD", "GBP"}:
        value = value.replace(",", "")
    else:
        value = value.replace(".", "").replace(",", ".")

    return Decimal(value), currency

def parse_steam_amount(amount: int | None) -> Decimal:
    """Convert a Steam order book amount to currency units."""
    if amount is None:
        return Decimal(0).scaleb(-2)

    return Decimal(amount).scaleb(-2)


def parse_steam_order_book_levels(orders: list[int] | None) -> list[GameStockOrderBookLevel]:
    """Decode Steam's alternating price and quantity values in source order."""
    if not orders:
        return []

    if not isinstance(orders, list) or len(orders) % 2:
        raise ValueError("Expected a Steam order book list of complete price/quantity pairs.")

    levels = []
    for raw_price, quantity in zip(orders[::2], orders[1::2], strict=True):
        levels.append(
            GameStockOrderBookLevel(price=parse_steam_amount(raw_price), quantity=quantity)
        )
    return levels
