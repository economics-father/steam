"""Export the Steam Community Market catalog to CSV using OpenBB."""
from openbb import obb
from openbb_core.app.model.abstract.error import OpenBBError


def main() -> None:
    try:
        book = obb.steam.price_history(
            provider="steam",
            item_name="AWP | Atheris (Battle-Scarred)",
        ).results

        print(book[0])
    except OpenBBError as exc:
        raise SystemExit(str(exc).strip()) from None




if __name__ == "__main__":
    main()
