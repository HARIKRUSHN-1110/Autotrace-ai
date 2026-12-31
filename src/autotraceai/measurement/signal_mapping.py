import math
import re
import pandas as pd


ALIASES = {
    "timestamp": ("timestamp", "time", "elapsed_time"),
    "vehicle_speed": ("vehicle_speed", "VehSpd", "VSS", "ego_speed"),
    "relative_distance": ("relative_distance",),
    "ttc": ("ttc", "time_to_collision"),
    "aeb_state": ("aeb_state",),
}


TARGET_UNITS = {
    "vehicle_speed": "km/h",
    "relative_distance": "m",
    "ttc": "s",
    "aeb_state": "",
}


FACTORS = {
    "km/h": {
        "km/h": 1,
        "kmh": 1,
        "kph": 1,
        "m/s": 3.6,
        "mph": 1.609344,
    },
    "m": {
        "m": 1,
        "cm": 0.01,
        "mm": 0.001,
        "km": 1000,
    },
    "s": {
        "s": 1,
        "sec": 1,
        "ms": 0.001,
        "us": 0.000001,
        "μs": 0.000001,
        "ns": 1e-9,
    },
}

# separates a signal name from its unit
def split_name(name):

    match = re.fullmatch(
        r"(.+?)\s*(?:\[([^\]]+)\]|\(([^)]+)\))\s*",
        name,
    )

    if match:
        return (
            match.group(1).strip(),
            match.group(2) or match.group(3),
        )

    return name, ""

# removes naming differences such as spaces, underscores and capital letters
def key(name):

    base, _ = split_name(name)

    return re.sub(r"[^a-z0-9]", "", base.lower())

# finds the matching signal or respects the engineer's explicit selection
def select_source(target, names, rule):

    if "source" in rule:

        matches = [
            name for name in names
            if name == rule["source"]
        ]

    else:

        aliases = {
            key(alias) for alias in ALIASES[target]
        }

        matches = [
            name for name in names
            if key(name) in aliases
        ]

    if not matches:
        raise ValueError(f"{target}: no matching channel")

    if len(matches) > 1:
        raise ValueError(f"{target}: ambiguous channels {matches}; choose one explicitly.")
    return matches[0]

# determines the correct unit conversion factor
def factor(unit, target_unit):

    unit = "".join(unit.casefold().split())

    if unit not in FACTORS[target_unit]:
        raise ValueError(f"Unsupported or unspecified unit" f"{unit!r} for {target_unit}" )

    return FACTORS[target_unit][unit]

# this allows the system to handle timestamps
def prepare_csv_frame(frame, config=None):

    rule = (config or {}).get("timestamp", {})

    name = select_source("timestamp", list(frame.columns), rule)

    _, header_unit = split_name(name)

    unit = (
        rule.get("unit")
        or header_unit
        or ("s" if name == "timestamp" else "")
    )

    times = (pd.to_numeric(frame[name], errors="raise") * factor(unit, "s"))

    if not all(math.isfinite(value) for value in times):
        raise ValueError("Timestamps must be finite numbers.")

    if name != "timestamp" and "timestamp" in frame.columns:
        raise ValueError("Another timestamp column already exists.")

    result = frame.rename(columns={name: "timestamp"}).copy()

    result["timestamp"] = times

    return result

# signal normalization and unit conversion
# below function returns two dictionary objects:
#       - normalized: signals ready for engineering algorithms
#       - coverage: info about available, unavailable and incorrectly configured signals
def normalize_signals(signals, config=None, *, legacy_csv_units=False):

    signals = list(signals)
    names = [signal.name for signal in signals]

    normalized = {}
    coverage = {}

    for target, target_unit in TARGET_UNITS.items():

        rule = (config or {}).get(target, {})
        source_name = None

        try:

            source_name = select_source(target, names, rule)

            signal = next(s for s in signals if s.name == source_name)

            metadata_unit = getattr(signal, "unit", "") or ""

            _, header_unit = split_name(source_name)

            source_unit = (rule.get("unit") or metadata_unit or header_unit)

            if (not source_unit and legacy_csv_units and source_name == target):
                source_unit = target_unit

            values = []

            # Categorical signal
            if target == "aeb_state":

                state_map = rule.get("states", {})

                for value in signal.values:

                    if pd.isna(value):
                        values.append(None)
                        continue

                    state = str(value).strip().upper()

                    state = str(state_map.get(state, state)).upper()

                    if state not in ("ON", "OFF"):
                        raise ValueError(f"Unknown AEB state {state!r}; configure states explicitly.")

                    values.append(state)

            # Numeric signal
            else:

                if (not rule.get("unit") and metadata_unit and header_unit):
                    if (factor(metadata_unit, target_unit) != factor(header_unit, target_unit)):
                        raise ValueError("Conflicting recorded units; confirm the correct unit.")

                scale = factor(source_unit, target_unit)

                for value in signal.values:

                    if pd.isna(value):
                        values.append(None)
                        continue

                    number = float(value) * scale

                    if not math.isfinite(number):
                        raise ValueError("Non-finite measurement value.")

                    values.append(number)

            if not any(value is not None for value in values):
                raise ValueError("No usable samples.")

        except (ValueError, TypeError) as exc:

            coverage[target] = {
                "status": "unavailable",
                "source": source_name,
                "reason": str(exc),
            }

            continue

        normalized[target] = type(signal)(
            name=target,
            timestamps=list(signal.timestamps),
            values=values,
            unit=target_unit,
        )

        coverage[target] = {
            "status": "available",
            "source": source_name,
            "source_unit": source_unit,
            "recorded_unit": metadata_unit or header_unit,
            "unit": target_unit,
        }

    return normalized, coverage

# handling of unavailable signals
# this is important when someone uploads general vehicle measurements without an AEB state signal

METRIC_INPUTS = {

    "activation_timestamp": ("aeb_state"),
    "deactivation_timestamp": ("aeb_state"),
    "active_duration": ("aeb_state"),
    "ttc_at_activation": ("aeb_state", "ttc"),
    "minimum_ttc": ("aeb_state", "ttc"),
    "speed_at_activation": ("aeb_state", "vehicle_speed"),
    "speed_at_deactivation": ("aeb_state", "vehicle_speed"),
    "speed_reduction": ("aeb_state", "vehicle_speed"),
    "average_acceleration": ("aeb_state", "vehicle_speed")
}


def missing_inputs(metric, normalized):

    return [
        name for name in METRIC_INPUTS[metric]
        if name not in normalized
    ]