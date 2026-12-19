# Rental Ranking

A desktop page that ranks 200 Boston listings. Each card prints five numbers that add to the score: a starting value, size, rent, minutes to South Station, and paid points assigned for this study. A slider scales one of those numbers. Choosing **Score** orders the list by the total.

**Live page:** https://rentalrankingmodel.vercel.app/

The page reads `data/frozen_listings.json`. You do not need Python to open the page.

## Run the page

You need Node.js 20 or later.

```bash
npm install
npm run dev
```

Open [http://localhost:4317](http://localhost:4317).

Check that every card matches the stored score at even weights:

```bash
npm run check:scores
```

A passing check prints:

```text
ok 200 listings match the model at even weights
```

## Rebuild the listings

You need Python 3.12 only if you want to rebuild the catalog. The first run downloads the UCI file.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m rental_ranking
```

On Windows, activate the environment with:

```bash
.venv\Scripts\activate
```

The pipeline keeps Boston rows that have a rent, a size, and a map point, then freezes 200 of them with seed `581`. Commute is the straight-line distance to South Station in kilometers, times `1.4`, divided by `15 km/h`. Paid tiers are assigned in that draw: 100 listings with no paid points, 50 with one level, and 50 with two. Nobody paid for a listing.

The run writes:
- `outputs/frozen_listings.json`
- `outputs/metrics.json`

The raw download is cached in `data/raw/` and is not committed. The page does not read `outputs/`. Copy a fresh run onto the page, then check it:

```bash
cp outputs/frozen_listings.json data/frozen_listings.json
npm run check:scores
```

## Data

*Apartment for Rent Classified* [Dataset]. (2019). UCI Machine Learning Repository. https://doi.org/10.24432/C5X623

**Download:** https://archive.ics.uci.edu/static/public/555/apartment+for+rent+classified.zip

## Files

| Path | What it is |
| :--- | :--- |
| `app/` | The ranking page |
| `data/frozen_listings.json` | The 200 listings the page reads |
| `data/raw/` | The downloaded UCI file, created by a rebuild |
| `outputs/` | Files written by `python -m rental_ranking` |
| `rental_ranking/` | The Python rebuild |
| `scripts/check-scores.mts` | The score check |
