"""Steam Community Market router."""

from openbb_core.app.model.command_context import CommandContext
from openbb_core.app.model.example import APIEx
from openbb_core.app.model.obbject import OBBject
from openbb_core.app.provider_interface import (
    ExtraParams,
    ProviderChoices,
    StandardParams,
)
from openbb_core.app.query import Query
from openbb_core.app.router import Router

router = Router(prefix="", description="Steam Community Market commands.")


@router.command(
    model="SteamCatalogItem",
    examples=[APIEx(parameters={"provider": "steam"})],
)
async def items(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Get one page or automatically collect the Steam Community Market catalog."""
    return await OBBject.from_query(Query(**locals()))


@router.command(
    model="GameStockOrderBook",
    examples=[
        APIEx(
            parameters={
                "provider": "steam",
                "item_name": "AK-47 | Searing Rage (Field-Tested)",
            }
        )
    ],
)
async def order_book(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Get an aggregated order book snapshot for an exact market item name."""
    return await OBBject.from_query(Query(**locals()))


@router.command(
    model="GameStockPriceHistory",
    examples=[
        APIEx(parameters={"provider": "steam", "item_name": "Dreams & Nightmares Case"})
    ],
)
async def price_history(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Get historical median sale prices and sales volumes for an exact market item name."""
    return await OBBject.from_query(Query(**locals()))


@router.command(
    model="GameStockListings",
    examples=[
        APIEx(
            parameters={
                "provider": "steam",
                "item_id": "G180720910B3004",
            }
        )
    ],
)
async def listings(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Collect active sell listings for a market item group."""
    return await OBBject.from_query(Query(**locals()))
