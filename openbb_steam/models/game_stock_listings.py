"""Shared contract for active market listings."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field


class GameStockListingsQueryParams(QueryParams):
    """Query active sell listings for a market item group."""

    item_id: str = Field(min_length=1, description="Market item identifier.")


class GameStockListingItemData(Data):
    """One active sell listing and the details of its asset."""

    listing_id: str = Field(min_length=1, description="Market listing identifier.")
    name: str = Field(description="Exact market item name.")
    asset_id: str | None = Field(default=None, description="Asset instance identifier.")
    quantity: int = Field(gt=0, description="Number of units in the listing.")
    price: Decimal | None = Field(
        default=None,
        ge=0,
        description="Buyer price per unit, including fees known to the source.",
    )
    currency: str | None = Field(default=None, description="ISO 4217 currency code.")
    seller_receives: Decimal | None = Field(
        default=None, ge=0, description="Seller proceeds per unit."
    )
    fee: Decimal | None = Field(
        default=None, ge=0, description="Known buyer surcharges per unit."
    )
    attributes: dict[str, Any] = Field(
        default_factory=dict, description="Reported item and instance attributes."
    )
    inspect_url: str | None = Field(default=None, description="Asset inspection link.")
    raw_data: dict[str, Any] = Field(description="Original listing record.")


class GameStockListingsData(Data):
    """Market listings collected in one scan."""

    group_id: str = Field(description="Market item group identifier.")
    market: str = Field(description="Market name.")
    snapshot_datetime: datetime = Field(description="Collection start time in UTC.")
    listings: list[GameStockListingItemData] = Field(
        description="Unique listings returned by the market."
    )
