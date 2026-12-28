"""Collect Steam listing snapshots and store them in Redis."""

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import sleep

import pandas as pd
from openbb import obb
from redis import Redis

from openbb_steam.models.game_stock_listings import GameStockListingsData

MAX_CONCURRENT_SNAPSHOTS = 10


def fetch_item_listing(item_id: str, redis: Redis) -> None:
    """Fetch one snapshot and store its listings."""
    listing = obb.steam.listings(provider="steam", item_id=item_id)

    listing_data: GameStockListingsData = listing.results[0]
    stamp = listing_data.snapshot_datetime.strftime("%d-%m-%Y %H_%M_%S")
    for lot in listing_data.listings:
        key = f"steam:listing:{stamp}:{lot.name}_{lot.listing_id}"
        redis.set(key, lot.model_dump_json())
        print(key, "added to redis")  # noqa: T201


def fetch_items(items_list: pd.DataFrame, redis: Redis) -> None:
    """Run each snapshot's fetch and Redis writes in one worker thread."""
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_SNAPSHOTS) as pool:
        pending = {
            pool.submit(fetch_item_listing, item_id, redis): item_id
            for item_id in items_list["item_id"]
        }
        for future in as_completed(pending):
            try:
                future.result()
            except Exception as exc:
                print(f"Snapshot failed for {pending[future]}: {type(exc).__name__}")  # noqa: T201


def main() -> None:
    """Collect the selected snapshots every ten minutes."""
    input_dir = Path(__file__).resolve().parent
    liquidity_path = os.getenv("LIQUIDITY_CSV") or input_dir / "liquidity.csv"
    catalog_path = os.getenv("STEAM_CATALOG_CSV") or input_dir / "list.csv"
    liquidity_df = pd.read_csv(liquidity_path)
    items_df = pd.read_csv(catalog_path).drop_duplicates(subset=["item_id"])
    combined_df = liquidity_df.merge(
        items_df, left_on="item_name", right_on="name", how="left"
    )
    only_liquid_df = combined_df[combined_df["liquidity_grade"].isin(["S", "A", "B"])]
    only_liquid_df = only_liquid_df.sort_values(by="liquidity_score", ascending=False)
    items = (
        only_liquid_df.dropna(subset=["item_id"])
        .drop_duplicates(subset=["item_id"])
        .iloc
    )

    with Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        decode_responses=True,
    ) as redis:
        while True:
            fetch_items(items, redis)
            sleep(3600)


if __name__ == "__main__":
    main()
