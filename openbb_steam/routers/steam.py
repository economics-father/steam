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
    model="SteamItem",
    examples=[APIEx(parameters={"appid": 730, "provider": "steam"})],
)
async def items(
    cc: CommandContext,
    provider_choices: ProviderChoices,
    standard_params: StandardParams,
    extra_params: ExtraParams,
) -> OBBject:
    """Get one page or automatically collect the Steam Community Market catalog."""
    return await OBBject.from_query(Query(**locals()))
