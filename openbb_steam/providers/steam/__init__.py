"""Steam provider."""

from openbb_core.provider.abstract.provider import Provider

from openbb_steam.providers.steam.models.steam_listings import SteamListingsFetcher
from openbb_steam.providers.steam.models.steam_order_book import SteamOrderBookFetcher
from openbb_steam.providers.steam.models.steam_price_history import (
    SteamPriceHistoryFetcher,
)
from openbb_steam.providers.steam.models.steam_stock_item import (
    SteamCatalogItemFetcher,
)

steam_provider = Provider(
    name="steam",
    description="Data provider for the Steam Community Market.",
    website="https://steamcommunity.com/market/",
    fetcher_dict={
        "SteamCatalogItem": SteamCatalogItemFetcher,
        "GameStockOrderBook": SteamOrderBookFetcher,
        "GameStockPriceHistory": SteamPriceHistoryFetcher,
        "GameStockListings": SteamListingsFetcher,
    },
)
