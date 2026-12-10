# UI build log

## What is wired

The screen reads `data/frozen_listings.json`, copied from `outputs/frozen_listings.json` on [Rental_Ranking_Model](https://github.com/Obarrie/Rental_Ranking_Model) `main` at `8804d2b0ad06460f017a3ea5e0b6cc2d22d16b0f`. That file is the 200-row Boston catalog (seed 581) and the centered EBM chips: `points_size`, `points_rent`, `points_commute`, `points_paid_boost`, and `baseline`. `fit_score` is the model's prediction.

The browser does not fit a model and does not invent a z-score. The Python package already checked that the chips add up (`display_total`) and that a weight vector changes the shown score by `baseline + points @ weight` (M1). The screen uses that identity:

```
score = baseline
  + weight_size * points_size
  + weight_rent * points_rent
  + weight_commute * points_commute * traffic_factor
  + weight_paid * points_paid_boost
```

Rent and commute lines are already signed. A slider does not flip the sign. It scales the stored line. Even weights are 1, 1, 1, 1. With the leave time at 10:00 (traffic factor 1), every card score equals that listing's `fit_score`.

The four printed lines plus the baseline are the same terms, each rounded to cents on its own. The baseline is one shared intercept, so the card does not move it by a cent to force the rounded figures to add. The exact score, before rounding, is the model sum.

There is no request-time call into the Python package. The frozen chips are the backend. Calling the fitter again would retrain, which this screen does not do.

The catalog has listing id, rent, square feet, bedrooms, coordinates, commute minutes, and the paid tier. It has no bathroom count, so the screen does not add a bathrooms control and does not invent bath numbers. It has no street address. The card is titled with the listing id. Sponsored is shown only when the paid tier is not 0. Tier 0's paid line is 0. The card never shows a rank number.

## Why each piece is here

The score is the model score, not a rank, so two listings can sit close together and the gap stays visible. The sponsored tag marks a study-injected paid tier. It is not a second card shape.

The list and the map show the same pile. The map is OpenStreetMap tiles with a South Station mark. The small circles are the pile. Selecting a card drops one teardrop on that listing's stored latitude and longitude, and choosing another card moves that pin. An in-place marker update left the teardrop on the previous point, so the pin is created again at the new coordinates when the selected id changes. Slider ticks do not change the selection, so they do not refit or rebuild the camera. The camera fits the pile only when the set of ids changes, and it flies only when the selected id changes. Dark mode inverts the tile pane only. The teardrop stays on the overlay, drawn red with a white center and a dark edge so it reads on light tiles and on the inverted dark tiles. The choice of mode is stored for the tab under `rr-color-mode`. Dark is the default.

Bedrooms, the max-rent cap, and the sort switches are on the first screen. They only change which rows are in the pile, or the order. They do not change a row's score. If the pile is empty, the sentence names bedrooms, the max rent, or the two together.

People narrow a search by bedrooms and bathrooms, and they look at what is around a place so it is not just a pin. `frozen_listings.json` has bedrooms and no bathroom field. A bathrooms control would have to be filled with made-up counts, so it is left off. There is no location box, county box, or address field. The catalog stays the frozen Boston list.

The area line stays on the card. The file does not store one, and it does not store a home address. The line is the compass direction from South Station, using the listing's stored latitude and longitude, plus a public place that sits in that direction (the harbor, Franklin Park, the Charles, and so on). It describes the surroundings. It is not a street address, and it does not change the score.

On a score-ordered page, the gap between two cards is easier to read if each card names the line that moves it most. Under the area note, one sentence names the largest of size, rent, commute, and paid, by absolute value. Ties keep the earlier name. The sentence updates when a weight changes the lines. It does not rescore the row. Sponsored stays on the card only when that listing's paid tier is not 0, which is the case a reader is guessing at when a high card might be there because of a sponsorship.

The leave-time control is the only personal question, and the only stored answer is yes or no for this tab (`rr-share-leave`). The clock itself is not stored. No address and no income are asked. Saying no does not turn the clock off.

## Commute and traffic

Commute minutes in the file are a frozen function of coordinates: great-circle distance to South Station, circuity 1.4, and 15 km/h. The model did not call a travel API. This screen does not either. No traffic API key is available.

A fixed weekday table scales the stored commute line and the displayed minutes. 10:00 is factor 1, so the fitted line is unchanged and the scores match the model. 08:00 and 17:00 are 1.45. Other hours are in `lib/traffic.ts`. Minutes past the hour use that hour's factor. This is not a new EBM evaluation.

## Smooth reorder

Dragging a weight was still glitchy after the first pass. A slow drag of Paid or Rent did three things at once.

Each pointer step set React state immediately. That re-rendered all 200 cards and the map on the same turn as the thumb. The row slide was started from a later animation frame, and the next pointer step's frame cleared that transform. The card snapped to its new layout position instead of continuing from where it was drawn. The order sentence was an `aria-live` region and its height could change, so the browser moved the scroll to follow the update.

The fix keeps the thumb on its own state, and applies the score on the next animation frame, one update per frame. Before that paint, the list scroll and the page scroll are put back where the drag started. Row motion uses the list's own `offsetTop` (the list is `position: relative`) and a Web Animations slide that is cancelled in the same layout pass, so a stale frame cannot wipe the position. The order sentence is a fixed height and is not a live region. The map is skipped when the pins, the membership, and the selection are unchanged, so a score tick does not call `fitBounds` or rebuild the camera. `fitBounds` still runs only when the set of listings changes. `flyTo` still runs only when the selected id changes.
