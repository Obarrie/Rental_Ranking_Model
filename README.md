Rental ranking model
CSC 581 pipeline that freezes a 200-listing Boston catalog and fits an additive score on rent, commute, size, and a study-assigned paid tier.

Run the model
From this directory, with Python 3.12:

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m rental_ranking
The first run downloads the UCI Apartments for Rent Classified 100K file. That table is semicolon-delimited. The pipeline keeps Boston, Massachusetts rows that have coordinates, monthly rent, and square feet, then samples 200 of them with seed 581. Commute minutes to South Station, Boston, are computed once from those coordinates and stored. Paid tiers are assigned in that same seeded draw: 100 tier 0, 50 tier 1, and 50 tier 2. They are not read from the file. If the download does not succeed, the program stops and does not create listings.

The run prints holdout R², M1 chip-identity mismatches, M2 monotonicity violations, M3 boost-removal share, and M4 mean absolute error of the recovered paid points. It also prints TreeSHAP compared with the EBM shapes. When the holdout R² gate and M4 both pass, the models are refit on all 200 rows and the script writes:

outputs/frozen_listings.json
outputs/metrics.json
The raw download is cached in data/raw/ and is not part of the source tree.

Data
Apartment for Rent Classified [Dataset]. (2019). UCI Machine Learning Repository. https://doi.org/10.24432/C5X623.

Ranking screen
Each card score is the fitted baseline plus the size, rent, commute, and paid lines. Weight sliders scale those stored lines. The model is not retrained here.

npm install
npm run dev
The dev server listens on port 4317.

npm run check:scores checks that even weights reproduce every fit_score in data/frozen_listings.json, and that the printed cents add up.