"""Export the Steam Community Market catalog to CSV using OpenBB."""
from openbb import obb
from openbb_core.app.model.abstract.error import OpenBBError


def main() -> None:
    try:
        book = obb.steam.order_book(
            provider="steam",
            item_name="★ Specialist Gloves | Emerald Web",
        ).results[0]

        print(book)
    except OpenBBError as exc:
        raise SystemExit(str(exc).strip()) from None




if __name__ == "__main__":
    main()
