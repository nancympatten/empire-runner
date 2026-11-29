from decimal import Decimal, getcontext

getcontext().prec = 40

# Each factor expresses how many SI base units equal one unit.
UNITS = {
    "length": {
        "m": Decimal("1"),
        "km": Decimal("1000"),
        "cm": Decimal("0.01"),
        "mm": Decimal("0.001"),
        "inch": Decimal("0.0254"),
        "ft": Decimal("0.3048"),
        "yard": Decimal("0.9144"),
        "mile": Decimal("1609.344"),
    },
    "mass": {
        "kg": Decimal("1"),
        "g": Decimal("0.001"),
        "mg": Decimal("0.000001"),
        "lb": Decimal("0.45359237"),
        "oz": Decimal("0.028349523125"),
    },
    "time": {
        "s": Decimal("1"),
        "min": Decimal("60"),
        "h": Decimal("3600"),
        "day": Decimal("86400"),
    },
    "volume": {
        "L": Decimal("1"),
        "mL": Decimal("0.001"),
        "US_gallon": Decimal("3.785411784"),
        "US_fl_oz": Decimal("0.0295735295625"),
    },
}

def conversion_factor(dimension, from_unit, to_unit):
    if dimension not in UNITS:
        raise ValueError(f"Unknown dimension: {dimension}")

    units = UNITS[dimension]
    if from_unit not in units or to_unit not in units:
        raise ValueError(
            f"Unknown or incompatible units: {from_unit} -> {to_unit}"
        )

    return units[from_unit] / units[to_unit]

def convert(value, dimension, from_unit, to_unit):
    return Decimal(str(value)) * conversion_factor(
        dimension, from_unit, to_unit
    )

def self_test():
    tests = [
        ("length", "km", "m", "1000"),
        ("length", "mile", "km", "1.609344"),
        ("length", "inch", "cm", "2.54"),
        ("mass", "kg", "g", "1000"),
        ("mass", "lb", "kg", "0.45359237"),
        ("time", "h", "min", "60"),
        ("volume", "L", "mL", "1000"),
        ("volume", "US_gallon", "L", "3.785411784"),
    ]

    for dimension, source, target, expected in tests:
        actual = conversion_factor(dimension, source, target)
        if actual != Decimal(expected):
            raise AssertionError(
                f"{source}->{target}: expected {expected}, got {actual}"
            )

    try:
        conversion_factor("length", "km", "kg")
    except ValueError:
        pass
    else:
        raise AssertionError("Incompatible units were not rejected")

    print(f"MATHEMATICAL SELF-TEST: PASS ({len(tests)} conversions)")
    print("INCOMPATIBLE UNIT TEST: PASS")
    print("NO API CALLS; NO CSV GENERATION; NO DEPLOYMENT")

if __name__ == "__main__":
    self_test()
