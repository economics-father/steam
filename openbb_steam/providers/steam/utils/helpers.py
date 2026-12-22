"""steam helper functions."""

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