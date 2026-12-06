from collections import defaultdict


def build_snapshot(rows):
    market_values = defaultdict(float)
    daily_changes = defaultdict(list)
    flow_values = defaultdict(float)

    for row in rows:
        key = f"{row['asset_type']}:{row['market']}"
        if row["market_value_usd"] is not None:
            market_values[key] += row["market_value_usd"]
        if row["net_flow_usd"] is not None:
            flow_values[key] += row["net_flow_usd"]
        if row["price_change_1d"] is not None:
            daily_changes[key].append(row["price_change_1d"])

    snapshot = []
    for key in sorted(set(market_values) | set(flow_values) | set(daily_changes)):
        changes = daily_changes[key]
        snapshot.append({
            "market": key,
            "market_value_usd": market_values[key] or None,
            "net_flow_usd": flow_values[key] or None,
            "average_change_1d": sum(changes) / len(changes) if changes else None,
        })
    return snapshot
