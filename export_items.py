"""Export the Steam Community Market catalog to CSV using OpenBB."""
from openbb import obb
from openbb_core.app.model.abstract.error import OpenBBError


def main() -> None:
    try:
        result = obb.steam.items(provider="steam")
    except OpenBBError as exc:
        raise SystemExit(str(exc).strip()) from None

    items = result.results
    if not items:
        print("Steam returned no items. No CSV was written.")  # noqa: T201
        return

    result.to_df().to_csv("list.csv", index=False, encoding="utf-8-sig")
    print(f"Exported {len(items)} items to list.csv")  # noqa: T201



if __name__ == "__main__":
    main()
