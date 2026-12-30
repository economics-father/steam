"""Steam Community Market implementation of the item catalog."""

import asyncio
from datetime import datetime, timezone
from typing import Any

from openbb_core.provider.abstract.fetcher import Fetcher

from openbb_steam.models.game_stock_item import (
    GameStockCatalogItemData,
    GameStockICatalogItemQueryParams,
)
from openbb_steam.providers.steam.utils.helpers import (
    convert_price_to_usd,
    parse_steam_price,
    steam_request,
)

ACTIONS_URL = "https://steamcommunity.com/market/actions"

class SteamCatalogItemFetcher(Fetcher[GameStockICatalogItemQueryParams, list[GameStockCatalogItemData]]):
    """Fetch Steam item catalog pages."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> GameStockICatalogItemQueryParams:
        """Validate the catalog query."""
        return GameStockICatalogItemQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: GameStockICatalogItemQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Fetch catalog items."""
        return await SteamCatalogItemFetcher.search(query, **kwargs)

    @staticmethod
    async def search(
        query: GameStockICatalogItemQueryParams, **kwargs: Any
    ) -> list[dict[str, Any]]:
        """Fetch one page and attach its application ID for normalization."""
        search_params: dict[str, int | str] = {
            "start": 0,
            "appid": 730,
            "count": 100,
        }

        if query.query:
            search_params["strQuery"] = query.query

        payload = await steam_request(
            ACTIONS_URL, "Search", [search_params],  **kwargs
        )

        total_count = payload["total_count"]
        items = list(payload.get("results", []))
        page_size = search_params["count"]

        offsets = range(page_size, total_count, page_size)

        # Concurrent threads limiter
        semaphore=asyncio.Semaphore(15)

        async def load_page(offset: int):
            async with semaphore:
                return await steam_request(
                ACTIONS_URL, "Search", [{**search_params, "start": offset}], **kwargs
            )

        pages = await asyncio.gather(
            *(load_page(offset) for offset in offsets)
        )

        for page in pages:
            items.extend(page.get("results", []))

        return items

    @staticmethod
    def transform_data(
        query: GameStockICatalogItemQueryParams,
        data: list[dict[str, Any]],
        **kwargs: Any,
    ) -> list[GameStockCatalogItemData]:
        """Normalize search rows into GameStockCatalogItemData records."""
        snapshot_datetime = datetime.now(timezone.utc)

        items = []
        for row in data:
            asset = row.get("asset_description") if isinstance(row, dict) else None

            min_price, currency = parse_steam_price(
                row.get("strMinSellSubtotal"),
                row.get("eCurrency")
            )

            items.append(GameStockCatalogItemData(
                name = asset.get("market_hash_name"),
                item_id=asset.get("market_bucket_group_id"),
                snapshot_datetime = snapshot_datetime,
                min_price = convert_price_to_usd(min_price, currency),
                raw_data = row,
                currency = "USD" if currency is not None else None,
                market="Steam"
            ))

        return items
