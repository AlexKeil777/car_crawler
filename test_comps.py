"""python test_comps.py: everything that runs without AutoScout24 and Copilot, a few seconds"""

import random
import statistics

from comps import THIS_YEAR, by_likeness, clean, estimate, fuel, gearbox, number, plausible, slug

# reading what AutoScout24 writes
assert [number(t) for t in ("219.850 km", "110 kW (150 PS)", "1.968 cm³", "unknown", None)] == [219850, 110, 1968, None, None]
assert [slug(t) for t in ("Citroën", "Model 3", "ID.3", "Mercedes-Benz", "../up!")] == ["citroen", "model-3", "id.3", "mercedes-benz", "up!"]
assert [fuel(t) for t in ("Benzin", "Elektro", "Elektro/Benzin", "Hybrid (Diesel/Elektro)", "Autogas (LPG)", None)] == ["petrol", "electric", "hybrid", "hybrid", "gas", None]  # fmt: skip
assert [gearbox(t) for t in ("Schaltgetriebe", "Schaltung", "Halbautomatik", None)] == ["manual", "manual", "automatic", None]

# Copilot's answer and a file edited by hand are not trusted: an impossible value counts as unknown
car = clean({"make": "Volkswagen", "model": "Golf", "year": 2016, "built_from": "2012 (Mk7)", "power_kw": "110 kW", "ccm": 2.0, "fuel": "diesel", "gearbox": "DSG"})
assert [car[k] for k in ("year", "built_from", "built_to", "power_kw", "ccm", "fuel", "gearbox")] == [2016, 2012, None, 110, None, "diesel", None]


# a made-up market with a known price formula
random.seed(0)


def offer(**known) -> dict:
    o = {"year": random.randint(THIS_YEAR - 14, THIS_YEAR - 1), "power_kw": random.choice([66, 85, 110, 162]), "ccm": 1968, "fuel": "diesel",
         "gearbox": random.choice(["manual", "automatic"]), "body": random.choice(["estate", "sedan/hatchback"]), "condition": "used"} | known  # fmt: skip
    o["km"] = known.get("km", (THIS_YEAR - o["year"]) * random.randint(8_000, 25_000))
    o["price"] = round((8_000 + 180 * o["power_kw"]) * 0.88 ** (THIS_YEAR - o["year"]) * (1 - o["km"] / 600_000) * random.uniform(0.95, 1.05))
    return o


market = [offer() for _ in range(1500)]
nonsense = [offer() | bad for bad in ({"price": 1}, {"price": 9_999_999}, {"power_kw": 1100}, {"ccm": 19_680}, {"km": 2_000_000}, {"km": None}, {"year": THIS_YEAR - 12, "km": 120}, {"year": THIS_YEAR + 1})]
unusual = [offer(year=THIS_YEAR - 12, power_kw=330, km=90_000 + n) | {"price": 45_000 + n} for n in range(3)]  # a dear sports version
unusual += [offer(year=THIS_YEAR - 4, km=170), offer(year=THIS_YEAR - 1, km=190_000), offer(fuel="electric", ccm=1)]  # all real
nonsense += [offer(year=THIS_YEAR - 12, power_kw=440) | {"price": 199}]  # the only one of its kind: nothing to compare its price with
good = plausible(market + unusual + nonsense + market[:100])  # the last 100 are listed twice
assert len(good) == len(plausible(market)) + len(unusual) >= 1490  # nonsense and cars listed twice go, the rest stays

known = offer(year=THIS_YEAR - 6, power_kw=110, km=90_000)
values, error = estimate(known, good)
assert abs(statistics.median(values) / known["price"] - 1) < 0.1 and error < 0.1 and max(values) - min(values) < 1

# year and gearbox not in the VIN: only offers from the years the type was built fill the gap
gaps = known | {"year": None, "gearbox": None, "built_from": THIS_YEAR - 7, "built_to": THIS_YEAR - 5}
assert {o["year"] for o in by_likeness(gaps, good)[:50]} <= {THIS_YEAR - 7, THIS_YEAR - 6, THIS_YEAR - 5}
values, _ = estimate(gaps, good)
assert abs(statistics.median(values) / known["price"] - 1) < 0.2 and max(values) > min(values)
print("ok")
