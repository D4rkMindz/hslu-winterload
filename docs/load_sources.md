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

Measured on 28.12.2026 for 01.10. to 27.12.2026, with three sources:

- Our store, read through the public API of the site.
- ENTSO-E, document type A65 (realised load), with the same client as the pipeline.
- Energy-Charts, `/public_power?country=ch`, field Load, averaged to hours.

## Findings

- ENTSO-E corrects the load about 3 to 4 weeks later. Our pipeline re-fetched only 7 days, so the store kept the first
  values.
- The last day that ENTSO-E has changed since we stored it is 04.12.2026.
- Stored values against ENTSO-E on 28.12. are 10.5% apart in October, 17.1% in November and 0.3% on 01.12. to 20.12.
- Early December is still broken at ENTSO-E.
- ENTSO-E and Energy-Charts still differ by 9 to 11% in clean weeks. They don't measure exactly the same thing, so
  Energy-Charts can't simply replace ENTSO-E as the label.
- On 14.12.2026 both sources still showed the broken November values.

## What it means for the live error

Live errors for November were measured against wrong values, for the model and for the baseline alike.
