# Car Crawler

Find out what a car is worth from what comparable cars are on the market for right now.

Give it a scan of a German registration document (Fahrzeugschein / Zulassungsbescheinigung Teil I) and the car's mileage. It looks up similar cars on [AutoScout24](https://www.autoscout24.de) and reports the median asking price, the price range, and a link to every comparable offer.

> **Status:** prototype. One script, one marketplace, German offers only.

## How it works

1. **Read the document.** The Claude CLI extracts the vehicle data from the scan: make, model, body variant, first registration, power, fuel.
2. **Search the market.** Playwright drives Microsoft Edge through AutoScout24's results for the same make, model, fuel and power, with a similar age and mileage.
3. **Compare.** Offers are narrowed to the same body variant and, optionally, to equipment named in the offer title. The median of what is left is the estimate.

## Requirements

- Python 3.10+
- Microsoft Edge
- [Claude Code](https://claude.com/claude-code) CLI, installed and logged in (only needed to read a scan)

## Installation

```
pip install playwright
```

`playwright install` is not needed, because the script uses the Edge already on your machine.

## Usage

```
python comps.py schein.pdf --km 160000
```

To compare only with cars that have certain equipment, pass a regular expression for the offer title (case-insensitive):

```
python comps.py schein.pdf --km 160000 --equip "\bm[ -]?(sport|paket)"
```

| Option | Default | Meaning |
| --- | --- | --- |
| `schein` | required | Scan of the registration document (PDF) |
| `--km` | required | The car's mileage |
| `--equip` | any | Regex that a comparable offer's title must match |
| `--years` | `1` | First registration ± this many years |
| `--km-tol` | `0.25` | Mileage ± this share (`0.25` = ±25 %) |

If there are too few offers, widen the search with `--years` or `--km-tol`.

### Output

The terminal shows the comparable offers, followed by the median, lowest and highest price. Two files are written next to the PDF:

| File | Content |
| --- | --- |
| `schein.vehicle.json` | The vehicle data read from the scan |
| `schein.offers.csv` | Every offer found, including those filtered out; `variant_ok` and `equip_ok` show why. Semicolon-separated, for German Excel |

The JSON file is reused on the next run. Edit it to correct a misread field, or delete it to read the scan again.

### Without a scan

If `schein.vehicle.json` already exists, neither the PDF nor the Claude CLI is used. You can write the file by hand and run the same command:

```json
{
  "make": "BMW",
  "model": "428I",
  "variant": "Gran Coupé",
  "first_registration": "2015-03",
  "power_kw": 180,
  "fuel": "benzin"
}
```

`fuel` is one of `benzin`, `diesel`, `elektro`, `hybrid_benzin`, `hybrid_diesel`, `lpg`, `cng`. Leave `variant` as `""` to accept every body type.

## Reading the result

The estimate is a starting point, not an appraisal:

- **Asking prices, not sale prices.** Cars often sell for less than advertised.
- **Dealer and private offers are mixed.** The `seller` column in the CSV tells them apart.
- **Condition is ignored.** Accidents, service history and number of owners are not considered.
- **Equipment is matched by title only.** An offer that mentions a package only in its description is missed.
- **Small samples are shaky.** Check how many comparable offers the median is based on.

## Known limitations

- **mobile.de is not supported.** Its bot check blocks the automated browser.
- At most 10 result pages (about 200 offers) are read, cheapest first. A very broad search therefore leaves out the expensive end and pulls the median down.
- Makes with accented names, such as Citroën, may not be found.
- A "Coupé" also matches "Gran Coupé" offers.
- The crawler relies on AutoScout24's page structure and can break when the site changes.

## Privacy

A registration document contains the holder's name and address. The scan is sent to Anthropic through the Claude CLI. The prompt asks for vehicle data only, so the holder's details should not end up in the JSON file. Do not commit scans to the repository.

## Tests

```
python test_comps.py
```

This checks the model and variant matching offline and prints `ok`. It does not test the scan reading or the crawling.
