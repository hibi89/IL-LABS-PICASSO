"""Independent development fixtures frozen before loading either application."""
import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from itertools import product


def units(value, scale=0):
    """Quantize an exact fraction to a signed integer in display units."""
    magnitude = abs(Fraction(value)) * 10**scale
    n, d = magnitude.as_integer_ratio()
    return (-1 if value < 0 else 1) * ((2*n + d) // (2*d))


def decimal(n, scale=0, sign=False):
    whole, remainder = divmod(abs(n), 10**scale)
    prefix = "-" if n < 0 else "+" if sign and n else ""
    return prefix + str(whole) + (f".{remainder:0{scale}d}" if scale else "")


def production(row):
    # Explicit offset and integer seconds. No product parsing or date utility.
    day = date.fromisoformat(row["instant"][:10])
    h, m, s = map(int, row["instant"][11:19].split(":"))
    offset = int(row["instant"][20:22]) * 60 + int(row["instant"][23:])
    if row["instant"][19] == "-":
        offset = -offset
    delta = (3600*h + 60*m + s + 60 * (540-offset)) // 86400
    need = (Fraction(row["orders"]) * (1 + Fraction(row["reserve"]) / 100)
            - Fraction(row["stock"]))
    pack = int(row["pack"])
    quantity = max(0, -(-need // pack)) * pack
    return ((day + timedelta(days=delta)).isoformat(), quantity,
            units(quantity * Fraction(row["rate"])))


def item(i, instant, amounts, branch="A"):
    keys = "orders stock reserve pack rate".split()
    return dict(branch=branch, instant=instant, item=f"T{i:05}",
                **dict(zip(keys, map(str, amounts), strict=True)))


def teams():
    times = ("2024-02-29T14:59:59+00:00", "2024-02-29T15:00:00+00:00",
             "2026-12-31T23:30:00-03:30", "2027-01-01T00:00:00+09:00",
             "2027-01-01T00:00:00+14:00", "2026-12-31T19:30:01+04:30")
    points = [(12, 0, 0, 1, "17.75"), (15, 0, 0, 1, "10.10"),
              (0, 0, 0, 999, 0), ("99999.999", 0, "100.00", 999, "99999.99"),
              ("0.001", "0.001", "0.01", 2, "1.25"),
              ("0.001", "0.999", "0.99", 7, "7.10"),
              ("9.999", "0.01", "0.11", 10, "2.49"), (5, 0, 100, 10, "0.05")]
    rng = random.Random(431006)
    points += [(decimal(rng.randrange(1, 10**8), 3),
                decimal(rng.randrange(0, 10**8), 3),
                decimal(rng.randrange(10001), 2), rng.randrange(1, 1000),
                decimal(rng.randrange(10**7), 2)) for _ in range(24)]
    for i, (instant, amounts) in enumerate(product(times, points)):
        row = item(i, instant, amounts, "AB"[i % 2])
        yield row, production(row)


def thousand():
    for i in range(1000):
        yield item(i, "2026-01-01T00:00:00+09:00", (15, 0, 0, 1, "10.10"))


def claim(a, b, scale, mode, variant="true"):
    before, after = Fraction(a), Fraction(b)
    x, y = units(before, scale), units(after, scale)
    delta = after - before
    if mode == "%":
        if before <= 0:
            return "0% 유지", "보류"
        delta = 100 * delta / before
    change = units(delta, scale)
    if variant == "step":
        change += 1 if change >= 0 else -1
    if variant == "sign":
        if not change:
            raise ValueError("zero has no direction")
        change *= -1
    direction = "상승" if change > 0 else "하락" if change < 0 else "유지"
    prior = "2023년" if variant == "period" else "2025년"
    text = (f"수율 | A공장 | {prior} {decimal(x, scale)}% → 2026년 "
            f"{decimal(y, scale)}% | {decimal(change, scale, True)}{mode} {direction}")
    return text, "일치" if variant == "true" else "불일치"


def reports():
    points = [("80", "84", 1), ("80", "83.1", 1), ("50", "49.95", 1),
              ("80.49", "84.51", 0), ("80.51", "84.49", 0), ("88", "88", 0),
              ("2", "1.975", 1), ("10", "10.005", 2)]
    rng = random.Random(431106)
    for i in range(22):
        points.append((decimal(rng.randrange(1000, 10000), 2),
                       decimal(rng.randrange(1000, 10000), 2), i % 7))
    for a, b, scale in points:
        for mode in ("%p", "%"):
            for kind in ("true", "step", "period", "sign"):
                if kind == "sign" and claim(a, b, scale, mode)[0].endswith("유지"):
                    continue
                text, expected = claim(a, b, scale, mode, kind)
                yield a, b, scale, mode, kind, text, expected
    prefix = "수율 | A공장 | 2025년 80% → 2026년 "
    yield "80", "83.1", 1, "%p", "hand", prefix+"83.1% | +4%p 상승", "불일치"
    yield "80", "84", 1, "%", "unit", prefix+"84% | +4% 증가", "불일치"
    yield "0", "4", 1, "%", "zero", "수율 | A공장 | 2025년 0% → 2026년 4% | +4% 증가", "보류"
    yield "80", "84.44", 1, "%p", "display", prefix+"84.4% | +4.4%p 상승", "보류"
    yield "80", "84", 1, "-", "free", "전반적인 품질 추이를 검토합니다.", "미검사"


def frozen():
    rows, scale, statements = list(teams()), list(thousand()), list(reports())
    assert production(scale[0]) == ("2026-01-01", 15, 152)
    assert rows[32][1] == ("2024-03-01", 12, 213)
    assert rows[0][1] == ("2024-02-29", 12, 213)
    assert sum(production(x)[2] for x in scale) == 152000
    assert "+4.0%p" in statements[0][5] and "+5.0%" in statements[4][5]
    assert units(Fraction("-0.005"), 2) == -1
    for cases in (rows, scale, statements):
        data = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
        print(len(cases), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    frozen()
