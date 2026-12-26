"""Shared contract for game stock price history."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field


class GameStockPriceHistoryQueryParams(QueryParams):
    """Query the price history of a market item."""

    item_name: str = Field(default="", description="Exact market item name.")


class GameStockPriceHistoryData(Data):
    """One historical price and sales volume observation for a market item."""

    name: str = Field(description="Market item name.")
    timestamp: datetime = Field(description="Historical observation datetime in UTC.")
    snapshot_datetime: datetime = Field(
        description="History collection datetime in UTC."
    )
    median_price: Decimal | None = Field(
        default=None, ge=0, description="Median sale price during the interval."
    )
    volume: int = Field(
        ge=0, description="Number of items purchased during the interval."
    )
    currency: str | None = Field(default=None, description="ISO 4217 currency code.")
    market: str = Field(description="Market name.")
    raw_data: dict[str, Any] = Field(description="Original historical price point.")
