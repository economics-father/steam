"""Steam Community Market order book fetcher."""

from datetime import datetime, timezone
from typing import Any

from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.abstract.fetcher import Fetcher

from openbb_steam.models.game_stock_order_book import (
    GameStockOrderBookItemData,
    GameStockOrderBookItemQueryParams,
)
from openbb_steam.providers.steam.utils.helpers import (
    parse_steam_amount,
    parse_steam_order_book_levels,
    parse_steam_price,
    steam_request,
)

ORDER_BOOK_URL = "https://steamcommunity.com/market/orderbook"


class SteamOrderBookFetcher(
    Fetcher[GameStockOrderBookItemQueryParams, list[GameStockOrderBookItemData]]
):
    """Fetch an order book snapshot from Steam Community Market."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> GameStockOrderBookItemQueryParams:
        """Validate the query with the shared order book model."""
        return GameStockOrderBookItemQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: GameStockOrderBookItemQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Load a game order book."""
        if not query.item_name.strip():
            raise OpenBBError("Steam order book requires a non-empty item_name.")

        payload = await steam_request(
            ORDER_BOOK_URL, "Load", [730, query.item_name], **kwargs
        )

        if not payload.get("success"):
            raise OpenBBError(
                f"Steam did not return an order book for {query.item_name!r}."
            )
        if not isinstance(payload.get("data"), dict):
            raise OpenBBError("Steam order book response is missing its book data.")

        return payload

    @staticmethod
    def transform_data(
        query: GameStockOrderBookItemQueryParams,
        data: dict[str, Any],
        **kwargs: Any,
    ) -> list[GameStockOrderBookItemData]:
        """Normalize Steam order book data."""

        book = data.get("data", {})
        _, currency = parse_steam_price(None, book.get("eCurrency", "USD"))

        return [
            GameStockOrderBookItemData(
                name=query.item_name,
                snapshot_datetime=datetime.now(timezone.utc),
                market="Steam",
                currency=currency,
                best_bid=parse_steam_amount(book.get("amtMaxBuyOrder")),
                best_ask=parse_steam_amount(book.get("amtMinSellOrder")),
                total_bid_quantity=book.get("cBuyOrders", 0),
                total_ask_quantity=book.get("cSellOrders", 0),
                bids=parse_steam_order_book_levels(book.get("rgCompactBuyOrders", [])),
                asks=parse_steam_order_book_levels(book.get("rgCompactSellOrders", [])),
                raw_data=data,
            )
        ]
