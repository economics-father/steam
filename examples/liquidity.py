"""Analyze CS2 item liquidity using the Steam price history and order book."""

import json
from argparse import ArgumentParser
from datetime import datetime, timedelta
from decimal import Decimal
from statistics import median, pstdev
from typing import Any

from openbb import obb
from openbb_core.app.model.abstract.error import OpenBBError

from openbb_steam.models.game_stock_order_book import GameStockOrderBookItemData
from openbb_steam.models.game_stock_price_history import GameStockPriceHistoryData

PARTICIPATION_RATES = (1, 5, 10, 20)
SCORE_WEIGHTS = {
    "adv_30": (20, True),
    "bid_depth_5": (20, True),
    "spread_pct_of_ask": (15, False),
    "local_turnover_pct": (15, True),
    "daily_volume_cv_pct": (10, False),
    "estimated_daily_gmv_30d": (10, True),
    "sell_slippage_100_pct": (10, False),
}


def ratio(numerator, denominator):
    """Return None when a metric lacks a usable denominator or input."""
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return Decimal(str(numerator)) / Decimal(str(denominator))


def percent(numerator, denominator):
    """Calculate a percentage when defined."""
    value = ratio(numerator, denominator)
    return value * 100 if value is not None else None


def history_metrics(history: list[GameStockPriceHistoryData], now: datetime) -> dict:
    """Use bucket timestamps; compute daily statistics on completed UTC days."""
    history = sorted(
        (row for row in history if row.timestamp < now), key=lambda row: row.timestamp
    )
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    first = history[0].timestamp if history else None
    daily_volume = {}
    daily_prices = {}
    for row in history:
        day = row.timestamp.date()
        daily_volume[day] = daily_volume.get(day, 0) + row.volume
        if row.median_price is not None and row.volume:
            daily_prices.setdefault(day, []).append(row.median_price)

    def daily_window(days):
        start = midnight - timedelta(days=days)
        if first is None or first > start:
            return []
        return [
            daily_volume.get((start + timedelta(days=i)).date(), 0) for i in range(days)
        ]

    week, month, quarter = (daily_window(days) for days in (7, 30, 90))
    total_month = sum(month) if month else None
    adv_7, adv_30 = ratio(sum(week), len(week)), ratio(total_month, 30)
    previous_week = daily_window(14)[:7]
    p10 = None
    if month:
        ordered = sorted(month)
        index = Decimal("0.1") * (len(ordered) - 1)
        lower = int(index)
        p10 = ordered[lower] + (index - lower) * (ordered[lower + 1] - ordered[lower])

    month_start = midnight - timedelta(days=30)
    rows = [
        row for row in history if month_start <= row.timestamp < midnight and row.volume
    ]
    currency_codes = {row.currency for row in rows}
    currency = next(iter(currency_codes)) if len(currency_codes) == 1 else None
    gmv = None
    if (
        month
        and rows
        and currency
        and all(row.median_price is not None for row in rows)
    ):
        gmv = sum(
            row.median_price * row.volume
            for row in rows
            if row.median_price is not None
        ) / Decimal(30)

    # Use one median of reported bucket medians per UTC day. For volatility,
    # compare consecutive observed UTC days only, without filling missing prices.
    prices = {
        day: median(values)
        for day, values in daily_prices.items()
        if currency and month_start.date() <= day < midnight.date()
    }
    returns = []
    for day in sorted(prices):
        previous = prices.get(day - timedelta(days=1))
        if previous is not None and previous > 0:
            returns.append(prices[day] / previous - 1)
    recent_prices = [
        p for day, p in prices.items() if day >= (midnight - timedelta(days=7)).date()
    ]
    previous_prices = [
        p
        for day, p in prices.items()
        if (midnight - timedelta(days=14)).date()
        <= day
        < (midnight - timedelta(days=7)).date()
    ]
    price_change = (
        percent(
            median(recent_prices) - median(previous_prices), median(previous_prices)
        )
        if recent_prices and previous_prices
        else None
    )
    momentum = ratio(adv_7, adv_30)
    versus_previous = ratio(adv_7, ratio(sum(previous_week), len(previous_week)))
    price_direction = (
        None
        if price_change is None
        else ("up" if price_change > 0 else "down" if price_change < 0 else "flat")
    )
    volume_direction = (
        None
        if versus_previous is None
        else (
            "up" if versus_previous > 1 else "down" if versus_previous < 1 else "flat"
        )
    )

    return {
        "history_currency": currency,
        "volume_24h_by_bucket_timestamp": sum(
            row.volume for row in history if row.timestamp >= now - timedelta(hours=24)
        )
        if first is not None and first <= now - timedelta(hours=24)
        else None,
        "volume_7d": sum(week) if week else None,
        "volume_30d": total_month,
        "volume_90d": sum(quarter) if quarter else None,
        "adv_7": adv_7,
        "adv_30": adv_30,
        "median_daily_volume_30d": median(month) if month else None,
        "minimum_daily_volume_30d": min(month) if month else None,
        "days_without_reported_sales_30d": month.count(0) if month else None,
        "p10_daily_volume_30d": p10,
        "top_3_days_volume_share_pct": percent(sum(sorted(month)[-3:]), total_month),
        "daily_volume_cv_pct": percent(pstdev(month), adv_30) if month else None,
        "daily_price_volatility_30d_pct": pstdev(returns) * 100
        if len(returns) >= 2
        else None,
        "daily_price_return_observations": len(returns),
        "volume_momentum_adv7_over_adv30": momentum,
        "volume_momentum_vs_previous_week": versus_previous,
        "median_price_change_vs_previous_week_pct": price_change,
        "price_volume_directions_vs_previous_week": {
            "price": price_direction,
            "volume": volume_direction,
        },
        "estimated_daily_gmv_30d": gmv,
    }


def sell_into_bids(
    bids, quantity: int, best_bid: Decimal | None, best_ask: Decimal | None
) -> dict:
    """Simulate filling a sell order against a static bid snapshot."""
    remaining = quantity
    gross = Decimal(0)
    for level in bids:
        filled = min(remaining, level.quantity)
        gross += level.price * filled
        remaining -= filled
        if not remaining:
            break
    filled = quantity - remaining
    vwap = ratio(gross, filled)
    return {
        "requested": quantity,
        "filled": filled,
        "unfilled": remaining,
        "vwap_filled": vwap,
        "slippage_pct_of_best_bid": percent(best_bid - vwap, best_bid)
        if best_bid and vwap is not None
        else None,
        "discount_pct_of_best_ask": percent(best_ask - vwap, best_ask)
        if best_ask and vwap is not None
        else None,
        "gross_filled": gross,
        "estimated_net_filled_after_fee": gross / Decimal("1.15"),
    }


def analyze(
    book: GameStockOrderBookItemData,
    history: list[GameStockPriceHistoryData],
    position: int,
) -> dict:
    """Combine historical volume and one order book snapshot."""
    metrics = history_metrics(history, book.snapshot_datetime)
    bids = sorted(book.bids, key=lambda level: level.price, reverse=True)
    bid, ask = book.best_bid or None, book.best_ask or None
    bid_depth = {
        band: sum(
            level.quantity
            for level in bids
            if level.price >= bid * (1 - Decimal(band) / 100)
        )
        if bid
        else 0
        for band in (1, 3, 5, 10)
    }
    ask_depth = (
        sum(
            level.quantity
            for level in book.asks
            if level.price <= ask * Decimal("1.05")
        )
        if ask
        else 0
    )
    spread = ask - bid if ask and bid else None
    settlement = bid / Decimal("1.15") if bid else None
    simulations = {
        size: sell_into_bids(bids, size, bid, ask)
        for size in sorted({10, 100, 1000, position})
    }
    fill_100 = simulations.get(100)
    adv_30 = metrics["adv_30"]
    p10 = metrics["p10_daily_volume_30d"]

    return metrics | {
        "item_name": book.name,
        "book_snapshot_utc": book.snapshot_datetime.isoformat(),
        "book_currency": book.currency,
        "best_bid": bid,
        "best_ask": ask,
        "listed_sell_units": book.total_ask_quantity,
        "requested_buy_units": book.total_bid_quantity,
        "spread": spread,
        "spread_pct_of_ask": percent(spread, ask),
        "estimated_net_best_bid_after_fee": settlement,
        "estimated_instant_roundtrip_loss_pct": percent(ask - settlement, ask)
        if ask and settlement
        else None,
        "bid_depth_units": bid_depth,
        "bid_depth_5": bid_depth[5],
        "ask_depth_5": ask_depth,
        "order_book_imbalance_5": ratio(
            bid_depth[5] - ask_depth, bid_depth[5] + ask_depth
        ),
        "turnover_pct": percent(adv_30, book.total_ask_quantity),
        "days_of_supply": ratio(book.total_ask_quantity, adv_30),
        "local_turnover_pct": percent(adv_30, ask_depth),
        "sell_scenarios": simulations,
        "sell_slippage_100_pct": fill_100["slippage_pct_of_best_bid"]
        if fill_100 and not fill_100["unfilled"]
        else None,
        "exit_days_by_participation_pct": {
            rate: {
                "adv_30": ratio(position, adv_30 * Decimal(rate) / 100)
                if adv_30 is not None
                else None,
                "p10_daily_volume": ratio(position, p10 * Decimal(rate) / 100)
                if p10 is not None
                else None,
            }
            for rate in PARTICIPATION_RATES
        },
    }


def add_scores(reports: list[dict]) -> None:
    """Rank comparable items with complete metrics and matching currencies."""
    for report in reports:
        report.update(liquidity_score=None, liquidity_grade=None)
    for currency in {report["book_currency"] for report in reports} - {None}:
        cohort = [
            report
            for report in reports
            if report["book_currency"] == report["history_currency"] == currency
            and all(report[key] is not None for key in SCORE_WEIGHTS)
        ]
        if len(cohort) < 2:
            continue
        for report in cohort:
            score = Decimal(0)
            for key, (weight, higher_is_better) in SCORE_WEIGHTS.items():
                value = report[key]
                better_than = sum(
                    (value > peer[key]) if higher_is_better else (value < peer[key])
                    for peer in cohort
                )
                ties = sum(peer[key] == value for peer in cohort) - 1
                score += weight * (better_than + Decimal(ties) / 2) / (len(cohort) - 1)
            report["liquidity_score"] = round(score, 2)
            report["liquidity_grade"] = next(
                grade
                for threshold, grade in (
                    (90, "S"),
                    (80, "A"),
                    (70, "B"),
                    (55, "C"),
                    (40, "D"),
                    (20, "E"),
                    (0, "F"),
                )
                if score >= threshold
            )


def json_value(value: Any) -> str:
    """Serialize decimals without conversion to binary floats."""
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def get_liquidity(item_name: str, *, position: int = 1000) -> dict[str, Any]:
    """Fetch one Steam item's metrics; a relative score requires a peer group."""
    if not item_name.strip():
        raise ValueError("item_name must not be empty")
    if position <= 0:
        raise ValueError("position must be positive")

    steam: Any = obb.steam  # ty: ignore[missing-attribute]  # Generated OpenBB extension.
    history = steam.price_history(provider="steam", item_name=item_name).results or []
    (book,) = steam.order_book(provider="steam", item_name=item_name).results
    report = analyze(book, history, position)
    report.update(liquidity_score=None, liquidity_grade=None)
    return report


def main() -> None:
    """Fetch and print a JSON liquidity report."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "item_names",
        nargs="+",
        help="Exact Steam market names. For ranking, use peers in the same category and price range.",
    )
    parser.add_argument(
        "--position",
        type=int,
        default=1000,
        help="Number of items in the position (default: 1000).",
    )
    args = parser.parse_args()
    if args.position <= 0:
        parser.error("--position must be positive")

    try:
        reports = [
            get_liquidity(name, position=args.position)
            for name in dict.fromkeys(args.item_names)
        ]
    except (OpenBBError, ValueError) as exc:
        raise SystemExit(str(exc).strip()) from None
    add_scores(reports)
    result = {
        "assumptions": [
            "Volume uses Steam bucket timestamps. 24h is an estimate; the 7/30/90-day windows use completed UTC days.",
            "Within covered windows, days with no returned buckets count as zero reported sales. Steam mixes daily and hourly buckets.",
            "GMV is estimated from bucket median prices times volume. Volatility uses consecutive daily returns of daily medians of reported bucket medians.",
            "Book counts are units, not distinct orders. Simulation uses visible levels; net proceeds use an approximate 15% fee markup without minimums or rounding.",
            "Score is relative to the supplied same-currency peers with complete metrics; supply comparable items from one category and price range.",
        ],
        "position_size": args.position,
        "items": reports,
    }
    print(json.dumps(result, ensure_ascii=True, indent=2, default=json_value))  # noqa: T201


if __name__ == "__main__":
    main()
