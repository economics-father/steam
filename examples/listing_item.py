"""Export the Steam Community Market catalog to CSV using OpenBB."""
from openbb import obb
from openbb_core.app.model.abstract.error import OpenBBError


def main() -> None:
    try:
        listing = obb.steam.listings(
            provider="steam",
            item_id="G180720910B3004",
        ).results

        print(listing)
    except OpenBBError as exc:
        raise SystemExit(str(exc).strip()) from None




if __name__ == "__main__":
    main()
