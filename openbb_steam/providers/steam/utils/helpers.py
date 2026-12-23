"""steam helper functions."""
import re
from decimal import Decimal

from aiohttp import ClientHttpProxyError, ClientResponseError
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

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

    if isinstance(exc, ClientHttpProxyError) and (exc.status == 502 or exc.status == 503):
        return 5.0

    return _rate_limit_wait(retry_state)


query_retry = retry(
    retry=retry_if_exception(_should_retry),
    stop=stop_after_attempt(15),
    wait=_retry_wait,
    reraise=True,
)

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