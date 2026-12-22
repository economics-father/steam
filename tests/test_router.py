"""Tests for the Steam router."""

import asyncio
from unittest.mock import AsyncMock, patch

from openbb_steam.routers import steam as module


def test_items_delegates_to_query():
    sentinel = object()
    with (
        patch.object(module, "OBBject") as obbject,
        patch.object(module, "Query") as query,
    ):
        obbject.from_query = AsyncMock(return_value=sentinel)
        result = asyncio.run(
            module.items(
                cc=None,
                provider_choices=None,
                standard_params=None,
                extra_params=None,
            )
        )
    assert result is sentinel
    query.assert_called_once()
