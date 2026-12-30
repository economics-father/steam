"""Steam Community Market price history fetcher."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.abstract.fetcher import Fetcher

from openbb_steam.models.game_stock_price_history import (
    GameStockPriceHistoryData,
    GameStockPriceHistoryQueryParams,
)
from openbb_steam.providers.steam.models.steam_stock_item import ACTIONS_URL
from openbb_steam.providers.steam.utils.helpers import (
    STEAM_CURRENCIES,
    convert_price_to_usd,
    steam_request,
)


class SteamPriceHistoryFetcher(
    Fetcher[GameStockPriceHistoryQueryParams, list[GameStockPriceHistoryData]]
):
    """Fetch the historical median sale price and volume of a CS2 item."""

    require_credentials = False

    @staticmethod
    def transform_query(params: dict[str, Any]) -> GameStockPriceHistoryQueryParams:
        """Validate the query with the shared price history model."""
        return GameStockPriceHistoryQueryParams(**params)

    @staticmethod
    async def aextract_data(
        query: GameStockPriceHistoryQueryParams,
        credentials: dict[str, str] | None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Fetch Steam's available price history."""
        if not query.item_name.strip():
            raise OpenBBError("Steam price history requires a non-empty item_name.")

        return await steam_request(
            ACTIONS_URL, "QueryPriceHistory", [730, query.item_name], **kwargs
        )

    @staticmethod
    def transform_data(
        query: GameStockPriceHistoryQueryParams,
        data: dict[str, Any],
        **kwargs: Any,
    ) -> list[GameStockPriceHistoryData]:
        """Convert each point to USD without resampling or rounding to cents."""
        snapshot_datetime = datetime.now(timezone.utc)
        prices = data.get("prices")
        if not isinstance(prices, list):
            raise OpenBBError(
                "Steam price history response is missing its prices list."
            )

        currency = STEAM_CURRENCIES.get(data.get("ecurrency"))
        points = []
        for index, point in enumerate(prices):
            try:
                if not isinstance(point, dict):
                    raise ValueError("Expected an object.")
                timestamp = datetime.fromtimestamp(point["time"], tz=timezone.utc)
                median = point.get("price_median")
                price = Decimal(str(median)) if median is not None else None
                points.append(
                    GameStockPriceHistoryData(
                        name=query.item_name,
                        timestamp=timestamp,
                        snapshot_datetime=snapshot_datetime,
                        median_price=convert_price_to_usd(price, currency),
                        volume=point["purchases"],
                        currency="USD" if currency is not None else None,
                        market="Steam",
                        raw_data=point,
                    )
                )
            except (
                InvalidOperation,
                KeyError,
                OSError,
                OverflowError,
                TypeError,
                ValueError,
            ) as exc:
                raise OpenBBError(
                    f"Invalid Steam price history point at index {index}: {exc}"
                ) from exc
        return points
