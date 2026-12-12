"""Charging efficiency, measured from the recorded minutes.

For every charging minute we know the energy that went into the battery
(`charge_wh`, at the battery) and the battery level before and after it. The
level gained times the rated capacity is the energy actually stored, so
stored / charged says how much of the charge survived. Minutes are grouped by
charge power and by starting level, so the best power and the level where
efficiency drops can be read off. Battery level is a whole percent, so one
minute is noisy; only the totals over many minutes mean anything.
"""

from __future__ import annotations

# Upper edge (W) of each charge power band, and the last one is open-ended.
POWER_BANDS = (300, 600, 1000, 1500, 2500)
SOC_BANDS = (50, 80, 90, 100)
MIN_CHARGE_WH = 1000  # a band with less than this charged is too thin to quote


def _band(value: float, edges: tuple[int, ...]) -> int:
    for i, edge in enumerate(edges):
        if value < edge:
            return i
    return len(edges)


def power_label(i: int) -> str:
    lo = 0 if i == 0 else POWER_BANDS[i - 1]
    return f"{lo}+ W" if i >= len(POWER_BANDS) else f"{lo}-{POWER_BANDS[i]} W"


def soc_label(i: int) -> str:
    lo = 0 if i == 0 else SOC_BANDS[i - 1]
    return f"{lo}-{SOC_BANDS[min(i, len(SOC_BANDS) - 1)]}%"


def measure_day(rows, rated_wh: float) -> list[dict]:
    """Charge, stored energy and minutes per (power band, level band) for one day.

    `rows` are minute rows in time order with ts, soc, charge_wh. A minute
    counts only when the next reading follows it directly and charging was
    the whole minute (no discharge in it).
    """
    out: dict[tuple[int, int], dict] = {}
    for a, b in zip(rows, rows[1:]):
        charge = a["charge_wh"] or 0.0
        if charge <= 0 or (a["discharge_wh"] or 0) > 0 or b["ts"] - a["ts"] != 60:
            continue
        if a["soc"] is None or b["soc"] is None:
            continue
        key = (_band(charge * 60, POWER_BANDS), _band(a["soc"], SOC_BANDS))
        cell = out.setdefault(key, {"power_band": key[0], "soc_band": key[1], "charge_wh": 0.0, "stored_wh": 0.0, "minutes": 0})
        cell["charge_wh"] += charge
        cell["stored_wh"] += (b["soc"] - a["soc"]) / 100 * rated_wh
        cell["minutes"] += 1
    return list(out.values())


def summarise(cells: list[dict]) -> dict:
    """Combine per-day cells into efficiency by power band and by level band."""

    def fold(key: str, label) -> list[dict]:
        acc: dict[int, dict] = {}
        for c in cells:
            a = acc.setdefault(c[key], {"charge_wh": 0.0, "stored_wh": 0.0, "minutes": 0})
            for k in a:
                a[k] += c[k]
        return [
            {
                "band": label(i),
                "charged_kwh": round(a["charge_wh"] / 1000, 2),
                "minutes": a["minutes"],
                "efficiency": round(a["stored_wh"] / a["charge_wh"], 3) if a["charge_wh"] >= MIN_CHARGE_WH else None,
            }
            for i, a in sorted(acc.items())
        ]

    total = sum(c["charge_wh"] for c in cells)
    stored = sum(c["stored_wh"] for c in cells)
    return {
        "overall": round(stored / total, 3) if total >= MIN_CHARGE_WH else None,
        "by_power": fold("power_band", power_label),
        "by_soc": fold("soc_band", soc_label),
    }
