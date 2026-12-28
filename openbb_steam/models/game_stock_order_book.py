"""Shared contract for providers that supply a order book of game stock item."""
from datetime import datetime
from decimal import Decimal
from typing import Any

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field


class GameStockOrderBookItemQueryParams(QueryParams):
    """Query an item catalog."""

    item_name: str = Field(default="", description="Market item name")


class GameStockOrderBookLevel(Data):
    """An aggregated order book price level."""

    price: Decimal = Field(
        gt=0,
        description="Price per item",
    )

    quantity: int = Field(
        gt=0,
        description="Number of items at this price level",
    )


class GameStockOrderBookItemData(Data):
    """An orderbook entry identified by its market hash name."""

    name: str = Field(description="market item name")
    snapshot_datetime: datetime = Field(description="market item observed datetime")
    currency: str | None = Field(default="USD", description="ISO 4217 currency code")

    best_bid: Decimal | None = Field(
        default=None,
        description="Highest available buy price",
    )

    best_ask: Decimal | None = Field(
        default=None,
        description="Lowest available sell price",
    )

    total_bid_quantity: int | None = Field(
        default=None,
        ge=0,
        description="Total quantity of items requested by buyers",
    )

    total_ask_quantity: int | None = Field(
        default=None,
        ge=0,
        description="Total quantity of items offered by sellers",
    )

    bids: list[GameStockOrderBookLevel] = Field(
        description="Buy orders sorted by descending price",
    )

    asks: list[GameStockOrderBookLevel] = Field(
        description="Sell orders sorted by ascending price",
    )

    raw_data: dict[str, Any] = Field(description="raw json catalog market item data")
    market: str = Field(default="Steam", description="market name")
