# User guide

**Order of work:** Farmer -> Farm -> Plot -> (Crops and varieties are pre-loaded) -> Cycle -> Planting -> Harvest -> Reports.

| Task | How |
|---|---|
| Register a farmer | Farmers > Add farmer. A name that already exists asks "Save anyway?" |
| Add a farm | Farms > Add farm: pick the responsible farmer |
| Add a plot | Plots > Add plot: farm, district, name; area is optional (blank = unknown, not zero) |
| Add a crop or variety | Crops: Add crop, or select a crop then Add variety |
| Start a production cycle | Cycles and plantings > add cycle: plot, season, start date (end date optional) |
| Record a planting | select the cycle > add planting: variety, planting date (inside the cycle), planted area (within the plot) |
| Record a harvest | Harvests > select a planting > Record harvest: date, harvested area, production in kg. 0 kg is allowed and means a failed crop |
| Stop using a record | select it > Deactivate. It disappears from pick-lists but stays in history and reports |
| Run a report | Reports > choose report > filters > Run report > Export CSV / Export JSON |

**Reading yields:** yield (t/ha) = harvested tonnes / actual harvested area. Totals by crop, district, season, farmer or farm are weighted
(total tonnes / total hectares). "NOT HARVESTED" has no yield; "HARVESTED - ZERO PRODUCTION" has yield 0.

**Messages:** a yellow warning means a rule was not met and nothing was saved. A red dialog means an unexpected problem; details are in `logs/cropyield.log`.
**Exports** are saved where you choose (default folder `exports/`); an existing file is never overwritten. CSV opens in Excel with accents intact.
