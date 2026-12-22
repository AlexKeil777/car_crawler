"""Comparable offers for the car on a Fahrzeugschein (Zulassungsbescheinigung Teil I).

    python comps.py f36_schein.pdf --km 160000 --equip "\\bm[ -]?(sport|paket)"

1. read_schein: the Claude CLI reads the scan (vehicle fields only) -> <pdf>.vehicle.json; edit that file to correct
   a field, delete it to read the scan again.
2. autoscout: AutoScout24's result pages in Edge (Playwright): same make, model, fuel and kW, first registration
   +- --years, mileage +- --km-tol. The offers are JSON inside the page.
3. All offers -> <pdf>.offers.csv; printed are the comparable ones: the Schein's body variant, and --equip in the title.

mobile.de is not crawled: it answers a Playwright-driven Edge with an Akamai bot check that never clears (18 Dec 2026).
"""

import argparse
import csv
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import Page, sync_playwright

AS24 = "https://www.autoscout24.de"
AS24_FUEL = {"benzin": "B", "diesel": "D", "elektro": "E", "hybrid_benzin": "2", "hybrid_diesel": "3", "lpg": "L", "cng": "C"}
MAX_PAGES = 10  # 20 offers a page

PROMPT = """Read the file {pdf}: a scanned German Zulassungsbescheinigung Teil I (Fahrzeugschein). Its text layer is \
unreliable, go by the image. Answer with one JSON object and nothing else. Vehicle data only: leave out the holder's \
name and address.
{{"make": the brand as car portals name it (e.g. "BMW", "Volkswagen", "Mercedes-Benz"),
 "model": field D.3 as printed (e.g. "428I"),
 "variant": the body variant as the maker sells it, decoded from fields D.2, 4 and 5 (e.g. "Gran Coupé", "Touring", \
"Avant", "Cabrio"); "" for the model's plain body,
 "first_registration": field B as "YYYY-MM",
 "power_kw": field P.2 (number),
 "ccm": field P.1 (number),
 "fuel": field P.3 as one of "benzin", "diesel", "elektro", "hybrid_benzin", "hybrid_diesel", "lpg", "cng",
 "hsn": field 2.1,
 "tsn": the first three characters of field 2.2}}"""


def norm(text: str) -> str:
    """Lower case letters and digits only: "Gran Coupé" and "GranCoupe" both hold "grancoup"."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def read_schein(pdf: Path) -> dict:
    cache = pdf.with_suffix(".vehicle.json")
    if cache.exists():
        return json.loads(cache.read_text("utf-8"))
    # The logged-in Claude CLI, as the IAM crawler calls it (oem_crawler.ask_claude), here with the Read tool for the scan.
    session = re.compile(r"CLAUDECODE$|CLAUDE_CODE_|CLAUDE_PID$|CLAUDE_AGENT_SDK_")
    out = subprocess.run(
        [shutil.which("claude") or "claude", "-p", "--model", "claude-opus-5-5", "--tools", "Read", "--allowedTools", "Read",
         "--output-format", "json", "--no-session-persistence", "--safe-mode", "--strict-mcp-config"],
        input=PROMPT.format(pdf=pdf), capture_output=True, text=True, encoding="utf-8", cwd=pdf.parent, timeout=300,
        env={k: v for k, v in os.environ.items() if not session.match(k)} | {"HOME": str(Path.home())},
    )  # fmt: skip
    try:
        answer = json.loads(out.stdout.strip().splitlines()[-1])["result"]
        vehicle = json.loads(re.search(r"\{.*\}", answer, re.S).group())
    except (IndexError, KeyError, AttributeError, TypeError, ValueError):
        sys.exit(f"The Claude CLI gave no vehicle data: {(out.stderr or out.stdout)[-500:]}")
    cache.write_text(json.dumps(vehicle, indent=1, ensure_ascii=False), "utf-8")
    return vehicle


def pick_model(models: list[dict], name: str) -> dict | None:
    """AutoScout24's model whose name starts the Schein's: "428" for "428I", "C 220" for "C 220 D"."""
    starts = [m for m in models if norm(m["label"]) and norm(name).startswith(norm(m["label"]))]
    return max(starts, key=lambda m: len(norm(m["label"])), default=None)


def page_data(page: Page, url: str) -> dict:
    page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    return json.loads(page.locator("script#__NEXT_DATA__").text_content(timeout=20_000))["props"]["pageProps"]


def autoscout(page: Page, v: dict, km: int, years: int, km_tol: float) -> list[dict]:
    # ponytail: the make's page address is guessed from its name (fails for "Citroën"); read the ids from /lst if it bites
    taxonomy = page_data(page, f"{AS24}/lst/{v['make'].lower().replace(' ', '-')}").get("taxonomy", {})
    make_id = next((k for k, label in taxonomy.get("makeLabels", {}).items() if norm(label) == norm(v["make"])), "")
    model = pick_model(taxonomy.get("models", {}).get(make_id, []), v["model"])
    if not model:
        sys.exit(f"AutoScout24 has no {v['make']} model whose name starts '{v['model']}'")
    year = int(v["first_registration"][:4])
    query = {
        "mmmv": f"{make_id}|{model['value']}||", "atype": "C", "cy": "D", "sort": "price", "desc": 0,
        "fregfrom": year - years, "fregto": year + years,
        "kmfrom": round(km * (1 - km_tol)), "kmto": round(km * (1 + km_tol)),
        "powertype": "kw", "powerfrom": v["power_kw"], "powerto": v["power_kw"],
    }  # fmt: skip
    if v.get("fuel") in AS24_FUEL:
        query["fuel"] = AS24_FUEL[v["fuel"]]
    offers, number, pages = {}, 1, 1
    while number <= min(pages, MAX_PAGES):
        data = page_data(page, f"{AS24}/lst?{urlencode(query)}&page={number}")
        pages = data.get("numberOfPages") or 1
        for listing in data.get("listings", []):
            car, seen = listing["vehicle"], listing.get("tracking", {})
            offers[listing["id"]] = {
                "site": "autoscout24",
                "price": listing["price"].get("priceRaw") or 0,
                "km": int(seen.get("mileage") or 0),
                "first_reg": seen.get("firstRegistration", ""),
                "body": car.get("variant") or "",
                "gearbox": car.get("transmission") or "",
                "title": f"{car.get('make')} {car.get('model')} {car.get('modelVersionInput') or ''}".strip(),
                "seller": listing.get("seller", {}).get("type", ""),
                "city": listing.get("location", {}).get("city", ""),
                "url": AS24 + listing["url"],
            }
        number += 1
        page.wait_for_timeout(2_000)  # a gap between two pages of the same site
    return list(offers.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("schein", type=Path, help="scan of the Zulassungsbescheinigung Teil I (PDF)")
    parser.add_argument("--km", type=int, required=True, help="the car's mileage")
    parser.add_argument("--equip", default="", help='regex a comparable offer\'s title matches, e.g. "\\bm[ -]?(sport|paket)"')
    parser.add_argument("--years", type=int, default=1, help="first registration +- this many years (default 1)")
    parser.add_argument("--km-tol", type=float, default=0.25, help="mileage +- this share (default 0.25)")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # offer titles hold characters a Windows console can't print

    v = read_schein(args.schein.resolve())
    print(f"{v['make']} {v['model']} {v['variant']}, {v['first_registration']}, {v['power_kw']} kW {v['fuel']}, {args.km:,} km")
    with sync_playwright() as p:
        # Edge with a window off the screen, as the IAM crawler runs it: bot checks tell a headless browser apart.
        browser = p.chromium.launch(channel="msedge", headless=False, args=["--window-position=-32000,-32000"])
        offers = autoscout(browser.new_page(locale="de-DE"), v, args.km, args.years, args.km_tol)
        browser.close()
    if not offers:
        sys.exit("No offers: widen --years or --km-tol")

    equip = re.compile(args.equip, re.I)
    for offer in offers:
        # ponytail: by the title alone, and "Coupé" also matches a Gran Coupé; read each offer's page (equipment list,
        # description) if offers that don't put the package in the title matter
        offer["variant_ok"] = norm(v["variant"]) in norm(offer["body"] + offer["title"])
        offer["equip_ok"] = bool(equip.search(offer["title"]))
    out = args.schein.with_suffix(".offers.csv")
    with out.open("w", newline="", encoding="utf-8-sig") as file:  # as Excel in German opens it
        writer = csv.DictWriter(file, offers[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(offers)

    comps = [o for o in offers if o["variant_ok"] and o["equip_ok"]]
    print(f"{len(offers)} offers on AutoScout24 -> {out.name}; {len(comps)} comparable (variant: {v['variant'] or 'any'}, equip: {args.equip or 'any'})")
    for o in comps:
        print(f"{o['price']:>7,} EUR  {o['km']:>7,} km  {o['first_reg']}  {o['gearbox']:<14.14}  {o['title'][:70]}\n    {o['url']}")
    if comps:
        prices = [o["price"] for o in comps]
        print(f"median {statistics.median(prices):,.0f} EUR, {min(prices):,} to {max(prices):,} EUR")


if __name__ == "__main__":
    main()
