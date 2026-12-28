# Which load data is right?

## Comparison

Each hour is compared with the same hour one week earlier (the error), and an hour-to-hour change above 25% counts as a
jump.

| Period | Stored: error, jumps | ENTSO-E on 28.12. | Energy-Charts on 28.12. |
|---|---|---|---|
| 08.10. to 31.10. | 7.7%, 4 | 6.3%, 0 | 6.0%, 0 |
| 01.11. to 15.11. | 15.7%, 14 | 5.9%, 0 | 5.9%, 0 |
| 16.11. to 30.11. | 25.3%, 23 | 6.8%, 0 | 7.5%, 0 |
| 01.12. to 14.12. | 33.1%, 17 | broken (min 88 MW) | 21.2%, 23 |

## How it was measured

Measured on 28.12.2026 for 01.08.2025 to 27.12.2026 (the first table from 01.10.2026), with three sources:

- Our store, read through the public API of the site.
- ENTSO-E, document type A65 (realised load), with the same client as the pipeline.
- Energy-Charts, `/public_power?country=ch`, field Load, averaged to hours.

## Findings

- ENTSO-E replaced its load values for 01.01. to 04.12.2026 (Swiss time) after we had stored them. August to December
  2025 and five sample weeks from April 2024 to November 2025 are unchanged. We stored January to September on 26. and
  29.10.2026, and 04.12. on 11.12.2026, so ENTSO-E changed them after those days. We don't know the exact day or the
  reason.
- Stored values against ENTSO-E on 28.12. are 10.5% apart in October, 17% in November and 0.3% on 01.12. to 20.12.
- For October and November the new values are plausible. Our pipeline re-fetched only 7 days, so the store kept the old
  ones. `weekly_training` now re-fetches 60 to 8 days ago. That doesn't reach changes that come later than 60 days.
- Newer isn't always better. Early December is still broken at ENTSO-E, and 01.07.2026 now has an hour with 17 MW.
- A re-fetch emptied two days. 12. and 14.12.2026 were stored at first, because the runs of 13. and 15.12. forecast all
  24 hours with them as the 48-hour lag. The next day's re-fetch left one valid hour each, and the champion had no
  forecast on four days. A re-fetch now keeps the stored day if the new one has fewer valid hours.
- ENTSO-E and Energy-Charts differ by 9 to 11% in October and November 2026, and by 5 to 7% in the last quarter of 2025.
  They don't measure exactly the same thing, so Energy-Charts can't simply replace ENTSO-E as the label.
- On 14.12.2026 Energy-Charts still showed the broken November values.

## The test year (23.09.2025 to 22.09.2026)

| | Stored in October | ENTSO-E on 28.12. | Energy-Charts on 28.12. |
|---|---|---|---|
| Error against the same hour one week earlier | 7.1% | 7.6% | 7.1% |
| Hours outside 2,000 to 15,000 MW | 0 | 11 | 5 |

67% of the hours changed by more than 1%, and the mean change is 7.9%. That is more than the 5.12% target, so the final
MAPE depends on the version of the labels. The final test uses the values stored in October 2026, because we had them
before we compared versions, and the newer one isn't clearly better. A re-fetch must start on 23.09.2026 or later.

This comparison read only the load of the test year. No model was scored on it. It does show roughly what the
seasonal-naive baseline will score there, because that baseline is the same hour one week earlier.

## What it means for the live error

Live errors for November were measured against wrong values, for the model and for the baseline alike.
