"""Calculate liquidity from a Steam catalog CSV or a plain-text item list."""

import asyncio
import csv
import json
import sys
from pathlib import Path
from typing import Any

from openbb_core.app.model.abstract.error import OpenBBError

from liquidity import add_scores, get_liquidity, json_value

MAX_CONCURRENT_ITEMS = 15


async def collect_liquidity(names: list[str]) -> list[dict[str, Any]]:
    """Collect item reports concurrently and return them in source order."""
    limit = asyncio.Semaphore(MAX_CONCURRENT_ITEMS)
    total = len(names)
    completed = 0
    failed = 0

    async def collect_item(index: int, name: str) -> dict[str, Any]:
        nonlocal completed, failed
        async with limit:
            print(f"[{index}/{total}] Processing: {name}", file=sys.stderr, flush=True)  # noqa: T201
            try:
                report = await asyncio.to_thread(get_liquidity, name)
            except (OpenBBError, ValueError) as exc:
                report = {"item_name": name, "error": str(exc).strip()}
                failed += 1

            completed += 1
            print(  # noqa: T201
                f"Completed: {completed}/{total} ({completed / total:.1%}) | "
                f"Remaining: {total - completed} | Successful: {completed - failed} | Failed: {failed}",
                file=sys.stderr,
                flush=True,
            )
            return report

    return await asyncio.gather(
        *(collect_item(index, name) for index, name in enumerate(names, start=1))
    )


def export_liquidity(source: Path, destination: Path) -> int:
    """Export one row per unique item and return the number of failed requests."""
    with source.open(encoding="utf-8-sig", newline="") as input_file:
        if source.suffix.lower() == ".csv":
            catalog = csv.DictReader(input_file)
            if "name" not in (catalog.fieldnames or []):
                raise ValueError(f"Expected a 'name' column in {source}")
            entries = (row.get("name") or "" for row in catalog)
        else:
            entries = iter(input_file)
        names = list(
            dict.fromkeys(name for entry in entries if (name := entry.strip()))
        )
    if not names:
        raise ValueError(f"No Steam item names in {source}")

    rows = asyncio.run(collect_liquidity(names))
    reports = [row for row in rows if "error" not in row]

    sys.stderr.write(f"Calculating scores and writing {destination.name}...\n")
    sys.stderr.flush()
    add_scores(reports)
    fields = list(
        dict.fromkeys(["item_name", "error", *(key for row in rows for key in row)])
    )
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, default=json_value)
                    if isinstance(value, dict)
                    else value
                    for key, value in row.items()
                }
            )

    return len(rows) - len(reports)


def main() -> None:
    """Read and write files next to this script."""
    directory = Path(__file__).resolve().parent
    destination = directory / "liquidity.csv"
    source = directory / "list.txt"
    if not source.exists():
        source = directory / "list.csv"
    try:
        failures = export_liquidity(source, destination)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    if failures:
        sys.stderr.write(
            f"{failures} item(s) failed; see the error column in {destination}.\n"
        )
        raise SystemExit(1)
    sys.stdout.write(f"Wrote {destination}\n")


if __name__ == "__main__":
    main()
