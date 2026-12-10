# Boston rental ranking

A ranking screen for the frozen Boston catalog from [Rental_Ranking_Model](https://github.com/Obarrie/Rental_Ranking_Model) (`main`, `8804d2b`). Each card score is the fitted baseline plus the size, rent, commute, and paid lines. Weight sliders scale those stored lines. The model is not retrained here.

## Run

```bash
npm install
npm run dev
```

The dev server listens on port **4317**.

`npm run check:scores` checks that even weights reproduce every `fit_score` in `data/frozen_listings.json`, and that the printed cents add up.
