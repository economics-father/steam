"""Active CS2 sell listings from Steam Community Market."""

import asyncio
from datetime import datetime, timezone
from typing import Any

from openbb_core.provider.abstract.fetcher import Fetcher

from openbb_steam.models.game_stock_listings import (
    GameStockListingItemData,
    GameStockListingsData,
    GameStockListingsQueryParams,
)
from openbb_steam.providers.steam.utils.helpers import (
    STEAM_CURRENCIES,
    convert_price_to_usd,
    parse_steam_amount,
    steam_request,
)

ACTIONS_URL = "https://steamcommunity.com/market/actions"
MAX_CONCURRENT_PAGES = 15


class SteamListingsFetcher(
    Fetcher[GameStockListingsQueryParams, list[GameStockListingsData]]
):
    """Collect Steam listing pages for a CS2 market group."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> GameStockListingsQueryParams:
        """Validate the shared listing query."""
        return GameStockListingsQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: GameStockListingsQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Fetch the first page, then load offset pages in bounded parallel batches."""

        print("Fetch start at", datetime.now())
        search_params = {"appid": 730, "strItemName": query.item_id}

        payload = await steam_request(
            ACTIONS_URL, "QueryListingsForItem", [search_params],  **kwargs
        )


        print(payload)
        total_count = payload["total_count"]
        items = list(payload.get("listings", []))
        page_size = 20

        # offsets = range(page_size, total_count, page_size)
        offsets = range(page_size, total_count, page_size)

        # Concurrent threads limiter
        semaphore=asyncio.Semaphore(15)

        async def load_page(offset: int):
            async with semaphore:
                return await steam_request(
                ACTIONS_URL, "QueryListingsForItem", [{**search_params, "start": offset}], **kwargs
            )

        pages = await asyncio.gather(
            *(load_page(offset) for offset in offsets)
        )

        for page in pages:
            items.extend(page.get("listings", []))

        print("Fetch finished at", datetime.now())
        return items




    @staticmethod
    def transform_data(
        query: GameStockListingsQueryParams, data: list[dict[str, Any]], **kwargs: Any
    ) -> list[GameStockListingsData]:
        """Normalize collected listings into one snapshot."""

        snapshot_datetime = datetime.now(timezone.utc)

        return [
            GameStockListingsData(
                group_id=query.item_id,
                market="Steam",
                snapshot_datetime=snapshot_datetime,
                listings=[
                    _normalize_listing(row)
                    for row in data
                ],
            )
        ]


def _normalize_listing(row: dict[str, Any]) -> GameStockListingItemData:
    """Convert Steam's numeric prices to USD and preserve the original listing."""
    asset = row["asset"]
    description = row["description"]
    currency = STEAM_CURRENCIES.get(row["eCurrency"])
    seller_receives = parse_steam_amount(row["unPricePerUnit"])
    fee = parse_steam_amount(row["unFeePerUnit"])
    actions = description.get("market_actions", [])
    return GameStockListingItemData(
        listing_id=row["listingid"],
        name=description["market_hash_name"],
        asset_id=asset["assetid"],
        quantity=asset["amount"],
        price=convert_price_to_usd(seller_receives + fee, currency),
        currency="USD",
        seller_receives=convert_price_to_usd(seller_receives, currency),
        fee=convert_price_to_usd(fee, currency),
        attributes={
            "asset_properties": asset.get("asset_properties", []),
            "asset_accessories": asset.get("asset_accessories", []),
        },
        inspect_url=actions[0]["link"] if actions else None,
        raw_data=row,
    )
