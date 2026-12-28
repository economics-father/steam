# Steam

An extension for the OpenBB Platform, generated with `openbb-cookiecutter`.

## Contents

- `openbb_steam/routers/steam.py`: commands under `obb.steam`.
- `openbb_steam/models/game_stock_item.py`: shared query and data models for the `SteamItem` catalog.
- `openbb_steam/models/game_stock_order_book.py`: shared query, snapshot, and price-level models for `GameStockOrderBook`.
- `openbb_steam/providers/steam/`: the `steam` adapter, including HTTP requests, response mapping, and Steam-specific fields.

## Docker Compose

From the project directory (`openbb-steam`), build and start OpenBB, the snapshot worker, Redis, and Redis Insight:

```bash
docker compose up --build -d
```

- OpenBB API documentation: <http://127.0.0.1:6900/docs>.
- Redis Insight: <http://127.0.0.1:5540>. The preconfigured `redis:6379` connection appears after you accept the terms on first use.
- Redis: `127.0.0.1:6379` from the host, or `redis:6379` from another Compose service.

Check Redis with `docker compose exec redis redis-cli ping`. Use `docker compose down` to stop the stack; Redis data and Redis Insight settings persist in named volumes.

### Sell listing snapshots

The `snapshots` service reads `openbb_steam/liquidity.csv` and `openbb_steam/list.csv` at startup. Compose mounts both files read-only and passes their container paths through `LIQUIDITY_CSV` and `STEAM_CATALOG_CSV`. Restart the worker after updating the inputs. The worker selects unique Steam `item_id` values for items graded `S`, `A`, or `B`, sorted by liquidity score. The current trial selection takes the first two items; the thread pool supports up to ten simultaneous snapshots. The next round starts ten minutes after the previous round finishes.

Each offer is saved as a JSON string under `steam:listing:<DD-MM-YYYY HH_MM_SS>:<name>_<listing_id>`. History does not expire automatically.

For analysis, match `listing_id` across hourly snapshots. A listing that disappears between complete scans was no longer visible; the snapshots do not tell you whether it sold or was withdrawn. Steam can also expose only a representative listing for a commodity rather than all units shown in its order book.

```bash
docker compose up --build -d snapshots
docker compose logs -f snapshots
docker compose exec redis redis-cli --scan --pattern 'steam:listing:*'
```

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

## GameStockOrderBook

`obb.steam.order_book()` returns one aggregated order book snapshot for a CS2 item (Steam app ID `730`). Pass the exact Steam market name as `item_name`, including any variant suffix such as `(Field-Tested)`. No Steam credentials are required. A catalog group ID does not identify a specific order book and is not part of the request or snapshot.

```python
from openbb import obb

book = obb.steam.order_book(
    provider="steam",
    item_name="AK-47 | Searing Rage (Field-Tested)",
).results[0]

print(book.best_bid, book.best_ask, book.currency)
for level in book.asks[:10]:
    print(level.price, level.quantity)
```

If you already have a catalog record for the exact variant, pass its `name` directly:

```python
book = obb.steam.order_book(provider="steam", item_name=item.name).results[0]
```

If a catalog record describes a group, supply the exact variant name instead. The command returns all price levels provided by Steam. To display fewer levels, slice `book.bids` and `book.asks` locally; there is no `depth` request parameter.

| Snapshot field | Meaning |
| --- | --- |
| `name`, `market` | Exact item name and source market. |
| `snapshot_datetime` | UTC observation timestamp assigned by the provider. |
| `currency` | ISO 4217 currency code from Steam, or `None` if the code is unrecognized. |
| `best_bid`, `best_ask` | Highest buy price and lowest sell price per item, as `Decimal` values in currency units. The Steam adapter uses `0.00` when a price is unavailable. |
| `total_bid_quantity`, `total_ask_quantity` | Item quantities reported by Steam for each side. |
| `bids`, `asks` | Aggregated price levels in Steam's order, with a `Decimal` `price` and an integer `quantity` per level. An empty side is `[]`. |
| `raw_data` | Unmodified Steam response payload under the outer `data` key. |

With the REST API running locally, request the same snapshot using:

```bash
curl.exe --get "http://127.0.0.1:6900/api/v1/steam/order_book" --data-urlencode "provider=steam" --data-urlencode "item_name=AK-47 | Searing Rage (Field-Tested)"
```

## GameStockListings

After rebuilding OpenBB, get a snapshot of active CS2 sell listings by group ID (`market_bucket_group_id` in Steam, `item_id` in the catalog):

```python
from openbb import obb

snapshot = obb.steam.listings(
    provider="steam", group_id="G180720910B3004"
).results[0]
print(len(snapshot.listings))
for listing in snapshot.listings[:5]:
    print(listing.listing_id, listing.price, listing.currency, listing.attributes)
```

The fetcher reads Steam's available pages and deduplicates them by listing ID. Each listing retains its exact variant name and original Steam record. The snapshot has one UTC collection start time. `price` is the per-unit sum of `unPricePerUnit` and `unFeePerUnit`, converted to currency units. `inspect_url` is the link as returned by Steam and may contain placeholders.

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
