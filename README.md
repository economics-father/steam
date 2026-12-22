# Steam

An extension for the OpenBB Platform, generated with `openbb-cookiecutter`.

## Contents

- `openbb_steam/routers/steam.py`: commands under `obb.steam`.
- `openbb_steam/models/game_stock_item.py`: shared query and data models for the `SteamItem` catalog.
- `openbb_steam/providers/steam/`: the `steam` adapter, including HTTP requests, response mapping, and Steam-specific fields.

## SteamItem

The shared catalog model identifies an item by `(appid, market_hash_name)` and stores its display name and type. The Steam adapter adds the search result identifier and optional market grouping metadata.

The query accepts `appid` (application ID), `query` (search text), `start` (offset), and `count` (requested page size). By default it returns one page for the given `appid`.

Use `all_pages=True` to paginate automatically. With an `appid`, it walks that application's catalog. Without an `appid`, it discovers and walks all applications listed by Steam Community Market. In this mode `count` is still the requested size of each page. No Steam credentials are required.

```python
from openbb import obb

page = obb.steam.items(appid=730, query="AK-47", start=0, count=20, provider="steam")
print(page.results)

cs2_catalog = obb.steam.items(appid=730, all_pages=True, count=100)
market_catalog = obb.steam.items(all_pages=True, count=100)
```

Automatic pagination sends requests sequentially with a pause between requests and removes repeated search rows per application. The catalog follows Steam search results, which can group item variants. A full-market scan can take a long time, and the market can change during the scan. If Steam rate-limits a request (HTTP 429), the provider reports the error instead of returning an incomplete catalog.

A second source for the same catalog can use `SteamItemQueryParams` and `SteamItemData` from `openbb_steam.models.steam_item` in its own OpenBB `Fetcher`, extending the models if it has source-specific fields. Register the fetcher under `"SteamItem"` in the new provider's `fetcher_dict`, install the provider extension, and rebuild OpenBB to select it through the existing `items()` command.

### CSV export

After installing the extension and rebuilding OpenBB, run `export_items.py` from this directory:

```bash
uv run python export_items.py
uv run python export_items.py --appid 730 --query "Clutch Case" --one-page
uv run python export_items.py --all-apps --output steam-market-items.csv
```

The default exports the full CS2 catalog to `steam-730-items.csv`. Use `--help` to see the options.

## Development

Create an environment with [uv](https://docs.astral.sh/uv/) and install the package in editable mode with its development dependencies:

```bash
uv sync
```

Build the `openbb` package so the new commands appear under `obb`:

```bash
uv run openbb-build
```

Lint, type check, and test:

```bash
uv run ruff format --check .
uv run ruff check .
uv run ty check openbb_steam
uv run pytest
```

Serve the commands over the REST API with `uv run openbb-api`.
