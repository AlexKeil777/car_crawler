# Car Crawler

Find out what a car is worth from what comparable cars are on the market for right now.

Give it a VIN (Fahrgestellnummer) and the mileage. It finds out which car that is, collects the offers for this make and model on [AutoScout24](https://www.autoscout24.de), trains a price model on them, and prints the car's value and the five most similar offers with links.

> **Status:** prototype. One marketplace, German offers only.

## How it works

1. **Decode the VIN.** The GitHub Copilot CLI searches the web for the car behind the VIN: make, model, year, power, displacement, fuel, gearbox, body.
2. **Collect the offers.** Every AutoScout24 offer in Germany for this make and model, sorted by relevance, with no other restriction. The site leaves out damaged cars by default. The offers are stored as JSON.
3. **Remove nonsense.** Typos (a price five times too high for the year and power, 857,899 km on a three-year-old car), placeholder prices, and cars listed twice.
4. **Train the model.** A random forest learns the price from 80 % of the offers. The other 20 % show how far off it typically is.
5. **Value the car.** The model gets the characteristics from step 1 and your mileage. Copilot then picks the five most similar offers.

The car is assumed to be used, in good condition and undamaged.

## Requirements

- Python 3.10+
- Microsoft Edge
- [GitHub Copilot CLI](https://docs.github.com/copilot/how-tos/copilot-cli), installed and logged in

## Installation

```
pip install playwright scikit-learn
```

`playwright install` is not needed, because the script uses the Edge already on your machine.

## Usage

```
python comps.py <VIN> <mileage in km>
```

For example, with a made-up VIN and the output shortened:

```
> python comps.py JMZKFGWMA00123456 85000
Mazda CX-5 2.5 Skyactiv-G 194 AWD, 85,000 km
  year ?, power_kw 143, ccm 2488, fuel petrol, gearbox automatic, body suv
  Not found for this VIN: year. Taken from similar offers unless you fill it in in data/JMZKFGWMA00123456.json
AutoScout24: 2,671 of 2,672 offers
2,671 offers -> data/mazda-cx-5.offers.json; 2,359 of them complete, plausible and not listed twice

Value: 21,519 EUR (asking price; on similar cars it had not seen, the model is typically 5% off)
  20,513 to 25,308 EUR, depending on year

  25,990 EUR   85,050 km  2021  143 kW  Mazda CX-5 2.5 194PS AWD Advantage 360°,Led,Shz
    Exact engine, AWD, automatic, and mileage; 2021 Advantage trim.
    https://www.autoscout24.de/angebote/...
  (four more)
```

This took 2 minutes. The 13,900 offers of the Mercedes-Benz C-Klasse took 6. A new VIN uses two Copilot requests, a known one uses one.

### Files

Everything is stored in `data/`, which git ignores:

| File | Content |
| --- | --- |
| `<VIN>.json` | What Copilot found out about the car, with its sources. Reused on the next run |
| `<make>-<model>.offers.json` | Every offer found, before nonsense is removed |

### When the VIN doesn't tell everything

A European VIN rarely holds the whole car. Mercedes-Benz, for example, encodes the engine but not the year; Volkswagen the year but not the engine. For anything missing, the script tries the values of the 50 offers most like the car, and prints the middle price and the range.

You usually know better: fill in or correct the field in `data/<VIN>.json` and run the same command again. Allowed values:

| Field | Values |
| --- | --- |
| `fuel` | `petrol`, `diesel`, `hybrid`, `electric`, `gas` |
| `gearbox` | `manual`, `automatic` |
| `body` | `sedan/hatchback`, `estate`, `convertible`, `coupe`, `suv`, `van`, `other` |

Delete the file to have the VIN looked up again.

## The model

A characteristic is used if sellers fill it in reliably **and** it is known for the car being valued:

| Characteristic | Filled in on AutoScout24 | Known from |
| --- | --- | --- |
| Mileage | 99–100 % | you |
| Year of first registration | 100 % | VIN (often the model year) |
| Power | 100 % | VIN |
| Displacement | 98–99 % | VIN |
| Fuel, gearbox, body | 100 % | VIN |
| Condition (new or used) | 100 % | assumed: used |

Measured on 2,650 Mazda CX-5 and 3,108 Mercedes-Benz C 220. New cars have no registration yet and count as this year's.

**Previous owners are left out.** No VIN lookup knows them, and AutoScout24 leaves them out of its result list. They would hardly change the value: in a test with the owner counts added, four or more owners instead of one lowered the price by about 1 %, and the model's average error improved by less than 1 %.

**Accuracy:** 100 used cars per model that the forest had not seen, compared with their asking price:

| | Mazda CX-5 | Mercedes-Benz C 220 |
| --- | --- | --- |
| Everything known | typically 8 % off | typically 10 % off |
| Gearbox unknown, year known to within 5 years | 10 % | 12 % |
| Engine, fuel and gearbox unknown | 10 % | 10 % |
| Only make, model and mileage known | 13 % | 18 % |

The error printed with each value is measured the same way, on the similar cars among the 20 % held back. It assumes that everything about the car is known, so with gaps look at the printed range as well.

## Reading the result

- **Asking prices, not sale prices.** Cars often sell for less than advertised.
- **Equipment, service history and accidents are not considered.** A well-equipped car is worth more than the estimate.
- **Check the decoded car.** Copilot can be wrong, and a wrong engine or year means a wrong value. The script prints what it found before it searches.

## Known limitations

- One search hands out at most 4,000 offers. For more common models the script repeats the search for each year of registration, so that it gets practically all of them (13,929 of 13,933 in a test).
- The script relies on the site's page structure and can break when that changes.
- Check the site's terms of use before you run this often or for business.

## Privacy

The VIN is sent to GitHub Copilot, which passes it on to the websites it looks it up on. Sellers' names and phone numbers are not stored.

## Tests

```
python test_comps.py
```

Checks everything that runs without AutoScout24 and Copilot, and prints `ok`: reading the offers, removing nonsense, finding similar offers, and the model on a made-up market.
