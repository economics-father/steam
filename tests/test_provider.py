"""Tests for the Steam provider."""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from aiohttp import ClientResponseError
from openbb_core.app.model.abstract.error import OpenBBError
from pydantic import ValidationError

from openbb_steam.providers.steam import steam_provider
from openbb_steam.providers.steam.models import steam_stock_item
from openbb_steam.providers.steam.models.steam_stock_item import SteamItemFetcher


def test_fetcher_dict():
    assert steam_provider.fetcher_dict == {"SteamItem": SteamItemFetcher}


def test_query():
    query = SteamItemFetcher.transform_query({"appid": 730})
    assert (query.appid, query.query, query.start, query.count) == (730, "", 0, 20)


@pytest.mark.parametrize("params", [{}, {"appid": 0}, {"appid": 730, "start": -1}])
def test_invalid_query(params):
    with pytest.raises(ValidationError):
        SteamItemFetcher.transform_query(params)


def test_fetch_catalog_page(monkeypatch):
    market_name = "Dreams & Nightmares Case"
    row = {
        "strHash": "search-row-key",
        "asset_description": {
            "appid": 730,
            "market_hash_name": market_name,
            "market_name": market_name,
            "type": "Base Grade Container",
            "market_bucket_group_id": "G18D2253004",
            "market_bucket_group_name": market_name,
        },
    }
    request = AsyncMock(return_value={"data": {"eResult": 1, "results": [row]}})
    monkeypatch.setattr(steam_stock_item, "amake_request", request)

    items = asyncio.run(
        SteamItemFetcher.fetch_data(
            {"appid": 730, "query": "Dreams & Nightmares", "start": 2, "count": 1}
        )
    )
    request.assert_awaited_once()
    assert request.call_args.args == (steam_stock_item.SEARCH_URL,)
    request_kwargs = request.call_args.kwargs
    assert request_kwargs["headers"] == {"x-valve-request-type": "queryAction"}
    assert request_kwargs["raise_for_status"] is True
    assert request_kwargs["params"]["q"] == "Search"
    assert json.loads(request_kwargs["params"]["qp"]) == [
        {"appid": 730, "start": 2, "count": 1, "strQuery": "Dreams & Nightmares"}
    ]
    assert items[0].model_dump() == {
        "appid": 730,
        "market_hash_name": market_name,
        "name": market_name,
        "item_type": "Base Grade Container",
        "market_bucket_group_id": "G18D2253004",
        "market_bucket_group_name": market_name,
        "search_hash": "search-row-key",
    }


def test_empty_page(monkeypatch):
    request = AsyncMock(return_value={"data": {"eResult": 1, "results": []}})
    monkeypatch.setattr(steam_stock_item, "amake_request", request)
    assert asyncio.run(SteamItemFetcher.fetch_data({"appid": 730})) == []
    assert json.loads(request.call_args.kwargs["params"]["qp"]) == [
        {"appid": 730, "start": 0, "count": 20}
    ]


def test_failed_search(monkeypatch):
    request = AsyncMock(return_value={"data": {"eResult": 2, "results": []}})
    monkeypatch.setattr(steam_stock_item, "amake_request", request)
    with pytest.raises(OpenBBError, match="eResult=2"):
        asyncio.run(SteamItemFetcher.fetch_data({"appid": 730}))


def test_rate_limited(monkeypatch):
    request = AsyncMock(side_effect=ClientResponseError(None, (), status=429))
    monkeypatch.setattr(steam_stock_item, "amake_request", request)
    with pytest.raises(OpenBBError, match="HTTP 429"):
        asyncio.run(SteamItemFetcher.fetch_data({"appid": 730}))


def test_auto_pagination_across_apps(monkeypatch):
    def page(start, total, *names):
        return {
            "data": {
                "eResult": 1,
                "start": start,
                "total_count": total,
                "results": [
                    {"strHash": name, "asset_description": {"market_hash_name": name}}
                    for name in names
                ],
            }
        }

    request = AsyncMock(
        side_effect=[
            {"data": {"rgApps": [730, 753]}},
            page(0, 3, "A"),
            page(1, 3, "A", "B"),
            page(0, 1, "A"),
        ]
    )
    monkeypatch.setattr(steam_stock_item, "amake_request", request)
    monkeypatch.setattr(steam_stock_item, "PAGE_DELAY_SECONDS", 0)

    items = asyncio.run(SteamItemFetcher.fetch_data({"all_pages": True, "count": 20}))

    assert [(item.appid, item.market_hash_name) for item in items] == [
        (730, "A"),
        (730, "B"),
        (753, "A"),
    ]
    load, *searches = request.await_args_list
    assert load.args == (steam_stock_item.APPS_URL,)
    assert load.kwargs["params"] == {"q": "Load", "qp": "[]"}
    assert [json.loads(call.kwargs["params"]["qp"])[0] for call in searches] == [
        {"appid": 730, "start": 0, "count": 20},
        {"appid": 730, "start": 1, "count": 20},
        {"appid": 753, "start": 0, "count": 20},
    ]
