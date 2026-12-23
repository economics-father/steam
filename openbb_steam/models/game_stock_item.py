"""Shared contract for providers that supply a catalog of game stock items."""
from datetime import datetime
from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field
from decimal import Decimal
from typing import Optional, Any


class GameStockICatalogItemQueryParams(QueryParams):
    """Query an item catalog."""
    query: str = Field(default="", description="Item search text.")


class GameStockCatalogItemData(Data):
    """A catalog entry identified by its market hash name."""
    name: str = Field(description="market item name")
    item_id: str = Field(description="market item id")
    snapshot_datetime: datetime = Field(description="market item observed datetime")
    min_price: Optional[Decimal] = Field(description="minimal market item price")
    raw_data: dict[str, Any] = Field(description="raw json catalog market item data")
    currency: str | None = Field(default="USD", description="ISO 4217 currency code")
    market: str = Field(default="Steam", description="market name")