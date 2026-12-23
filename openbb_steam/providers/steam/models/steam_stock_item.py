"""Steam Community Market implementation of the item catalog."""
import asyncio
import json
from typing import Any

from datetime import datetime, timezone

from openbb_core.provider.abstract.fetcher import Fetcher
from openbb_core.provider.utils.helpers import amake_request
from openbb_steam.models.game_stock_item import GameStockICatalogItemQueryParams, GameStockCatalogItemData
from openbb_steam.providers.steam.utils.helpers import query_retry, parse_steam_price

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

        payload = await SteamCatalogItemFetcher.request(
            ACTIONS_URL, "Search", [search_params],  **kwargs
        )

        total_count = payload["total_count"]
        items = list(payload.get("results", []))
        page_size = search_params["count"]

        offsets = range(page_size, total_count, page_size)

        # Concurrent threads limiter
        semaphore=asyncio.Semaphore(15)

        async def load_page(offset: int, **kwargs):
            async with semaphore:
                return await SteamCatalogItemFetcher.request(
                ACTIONS_URL, "Search", [{**search_params, "start": offset}], **kwargs
            )

        pages = await asyncio.gather(
            *(load_page(offset) for offset in offsets)
        )

        for page in pages:
            items.extend(page.get("results", []))

        return items

    @staticmethod
    @query_retry
    async def request(
        url: str, action: str, arguments: list[dict], **kwargs: Any
    ) -> dict[str, Any]:
        """Send a Steam query action and return its data object."""

        print("Sending request...", action, arguments)
        response = await amake_request(
            url,
            params={"q": action, "qp": json.dumps(arguments)},
            headers={
                "x-valve-request-type": "queryAction",
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,"
                    "image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,"
                    "application/signed-exchange;v=b3;q=0.7"
                ),
                "Accept-Language": "en-US;q=0.8,en;q=0.7",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/159.0.0.0 Safari/537.36"
                ),
            },
            raise_for_status=True,
            proxy = "http://pxsmmjpz-rotate:6ru1umhwfyfp@p.webshare.io:80/",
            timeout=180,
            **kwargs,
        )

        return response.get("data")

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
                min_price = min_price,
                raw_data = row,
                currency = currency,
                market="Steam"
            ))

        return items
