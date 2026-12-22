"""Shared contract for providers that supply a catalog of game stock items."""

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.query_params import QueryParams
from pydantic import Field


class GameStockItemQueryParams(QueryParams):
    """Query an item catalog."""
    query: str = Field(default="", description="Item search text.")


class GameStockItemData(Data):
    """A catalog entry identified by its market hash name."""
    name: str = Field(description="market item name")
    item_type: str | None = Field(default=None, description="Steam item type.")
