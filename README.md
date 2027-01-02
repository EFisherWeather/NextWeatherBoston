# CBS Boston Weather Center

Snow, rain and odds graphics for central and eastern Massachusetts, southern New Hampshire and Rhode Island, sized for TV (1920x1080), feed (1080x1350) and story (1080x1920), plus animations.

## Put it online
1. Make a new GitHub repository and upload everything here, including the hidden `.github` folder.
2. In the repository: Settings > Pages > Source: **GitHub Actions**.
3. Actions > Update model data > Run workflow. The link to the site shows when it finishes.

After that it refreshes four times a day. If the ECMWF or the AIFS cannot be loaded, the old page stays up. Any other missing model is skipped and named on the page.
The `data.json` in this folder is a made-up sample storm. The first good run replaces it on the website.

## Change things
Everything is in `config.js`: highlighted counties, towns, weights, time windows, logos and colors.

## How the blend works
| Hours out | Snow, rain and wind | Temperature |
|---|---|---|
| Under 36 | ECMWF 30, REFS 30, AIFS 20, HRRR 10, NBM 10 | ECMWF 30, ICON 30, REFS 20, NBM 20 |
| 36 to 72 | ECMWF 30, AIFS 30, GFS 20, REFS 20 | ECMWF 40, ICON 40, NBM 20 |
| 72 to 168 (7 days) | AIFS 50, AI-GFS 30, EPS 20 (AIFS and AI-GFS single runs) | AIFS 40, ICON 40, ECMWF 20 |
| 168 to 336 (14 days) | AIFS ensemble 60, AI-GFS ensemble 40 | The same |

- Amounts are blended in 6-hour pieces. Each piece uses the weights for its own hours, then the pieces are added.
- Snowfall never uses the GFS. Its share goes to the HRRR, the best scorer on the March 2023 nor'easter, then to the NBM after the HRRR ends at hour 48. That is the `notForSnow` line in `config.js`. Rain and wind still use the GFS.
- Temperature weights are the `t` lists in `config.js`, and `w` is for everything else. On the page, the sliders under a temperature graphic change only temperature.
- The ICON is the German weather service's global model (Deutscher Wetterdienst, CC BY 4.0). Only its 2 meter temperature is read, from the 00Z and 12Z runs, which reach 180 hours. Ranges and chances use 20 of its 40 ensemble runs, to keep the download under 1 GB. If the German server is slow, the update gives up on it after 10 minutes and the other models share its part.
- The GFS has no weight in temperature. Its own true highs and lows are still used to correct every model for peaks that 6-hourly readings miss.
- Chances and ranges need whole-period totals, so they use the weights for the hour the period ends.
- Amounts use the main run of the ECMWF, AIFS, GFS, AI-GFS, HRRR and NBM, and the member average of the REFS and EPS.
- Chances use the matching ensemble (EPS, AIFS ENS, GEFS, AIGEFS, REFS). HRRR and NBM count as one run each.
- REFS here is the main RRFS run plus its five members. They stop 60 hours after they start, so the main RRFS run carries the REFS share from there to hour 72.
- The AI-GFS has no snow field. Its snow is worked out from its temperatures near the ground, at 925 mb and at 850 mb, at 10:1.
- If a model is missing, the others in its window are rescaled to 100%.

## Past day 7: chances only
Any period that ends more than 7 days out shows chances, never amounts, on the maps, the town graphic and the town table.

## Graphics font
Graphics use TT Norms Pro Medium in capitals when it is installed on the computer making them, and Montserrat Medium otherwise.
Use Chrome or Edge: Safari does not let web pages use fonts a person installed. The page says which font it is using.
TT Norms Pro is a licensed font and this site is public, so never add its files here.

## Tests
`node tools/test_blend.mjs` and `python tools/test_collect.py`. Both run without a connection.
`tools/make_sample.py` rebuilds the sample storm. `tools/make_basemap.py` rebuilds the map area.

## Ski areas page
`ski.html` draws the WPC 48-hour snow ranges for ski areas. `tools/ski.py` downloads them at each update, after the models. To add or drop a mountain or change a region, edit `ski-settings.json`: each place is state, latitude, longitude, and each view lists the mountains it shows.

## New England Climatology page
`climatology.html` shows temperature statistics and daily records. At each update `tools/records.py` reloads the daily record highs and lows and `tools/stats.py` recalculates every statistic from each station's full daily history in NOAA's ACIS database. They write `climate-records.json` and `climate-stats.json`. A city that cannot be loaded keeps its last numbers. `climate-stats.js` holds the original numbers through April 7, 2026: they are the backup, and each update is checked against them (see `check` in `climate-stats.json`). Check with `python tools/test_records.py` and `python tools/test_stats.py`. Charts use Chart.js 4.4.1 (MIT license), kept in `chart.umd.js`.

## Wind
The Wind gusts and Sustained wind tabs use the same model runs and weights as the snow and rain. `tools/wind.py` downloads them after the rest and writes `wind.json`, which the page loads the first time a wind tab is opened. Each number is the strongest wind in its period, in mph, 10 meters up. The AIFS and AI-GFS do not forecast gusts, so theirs are estimated from their sustained wind. Any model that could not be read is listed under `skipped` in `wind.json`. The speeds offered for the chances are in `config.js`, under `wind`. `tools/make_sample.py` also writes a made-up `wind.json` for testing: do not upload it.

## Terrain snow
`terrain.html` and `terrain.js` draw snow on the real hills for central MA and southern NH, northern and southern Vermont, the White Mountains and western Maine. `tools/terrain.py`, run by `collect.py`, writes two files per region: `terrain-NAME.json` (how much snow each model gives at a ladder of heights) and `terrain-NAME-more.json` (the same before the snow ratio, and the water, for comparisons). The browser adds the elevation of every spot (USGS and NOAA data, from the public Terrain Tiles on AWS) and blends the models with the `weights` in `terrain-settings.json` (ECMWF, REFS, HRRR and NBM only, separate from the model center's weights). `terrain-settings.json` holds the regions, towns and peaks. The side views (roads, and lines from summit to summit along the ski ranges) are in `terrain-roads.json`. The Pennsylvania region is only for testing: delete its entry when you are done with it. Past storms are worked out once and then reused. One that would start more than 26 minutes into an update waits for the next update. `tools/test_terrain.py` checks the method.

`tools/ratio.py` sets how fluffy the snow is, for the terrain page and the model center. It reads the modeled soundings every 3 hours (the HRRR, then the ECMWF, to 72 hours), finds what share of the lift inside cloud is between -12 and -18 C, and turns it into inches of snow per inch of water with `CURVE`. The curve was fitted to daily observers in three storms (March 2023, January 2026, February 2026). Add storms and refit it when there are more: the top end rests on one storm. Snow near melting keeps the model's own ratio. The Snow ratio buttons on the model center switch it off.

## Mountain snow (mountains.html)

Hour by hour snow at the base, middle and top of 14 ski areas. `tools/mountains.py` writes `mountains.json` at each update, using the terrain snow method in hourly steps (3-hour steps after 48 hours).

- `mountains-settings.json` holds the mountains, their base and top heights, the model shares, the range and the storms to replay.
- `range` is how real reports compared with the forecast. In the March 2023, January 2026 and February 2026 storms, 67% of 128 observers above 1,000 feet were between 65% and 130% of it.
- `tools/test_mountains.py` tests it offline.

## Live radar

`radar.html` shows NOAA's MRMS radar mosaic for New England and Southern New England. The browser reads it straight from NOAA (opengeo.ncep.noaa.gov), so it does not wait for the 4 daily model runs. The page checks for a new scan every 2 minutes and NOAA keeps the last 2 hours.

- `radar.js` turns NOAA's colors back into echo strength, then recolors it: green, yellow and red for rain, and blue, white and pink for snow. Rain or snow comes from NOAA's precipitation type layer, which has no sleet or freezing rain category.
- `radar-settings.json` holds the two map areas, the towns on each and the minutes between loop frames.
- `radar-map.json` holds the borders. `tools/make_radar_map.py` rebuilds it if you want a different area.

## Sun tracker
`sun.html` and `sun.js` draw the sun's path for any date and city, with sunrise, sunset, civil twilight, length of daylight and the highest sun angle. Nothing is downloaded: the times come from NOAA's solar equations, worked out in the browser, so it does not wait for the model runs. Our area's towns come from `config.js`. The rest of the country is the `US` list near the top of `sun.js`, one `name|latitude|longitude|time zone letter` per city. The Boston skyline is the `boston` drawing in `sun.js`. The City skyline is made up, not a real place. My picture takes a file from your computer for that visit only: a wide PNG with a see-through sky works best.

## Rain and snow reports (cocorahs.html)

Reads CoCoRaHS observer reports straight from data.cocorahs.org each time the page is opened. There is no update job.

- Shows precipitation, new snow, snow on the ground and snow ratio for one day, 7, 30 or 90 days, or any dates up to a year apart. Massachusetts reports start in 2009.
- `cocorahs-settings.json` holds the map areas, the towns and the past-storm shortcuts.
- `tools/test_cocorahs.mjs` checks the math (`node tools/test_cocorahs.mjs`).
- The data is CC BY 4.0, so keep the source line on the graphics.

## Coast and rivers (water.html, water.js)
Read live from NOAA by the page: gauge levels, NWS forecasts, flood stages and past crests (NWPS), river ensembles (HEFS, experimental, at most 100 runs per request), tide gauges and tide predictions (CO-OPS). `tools/surge.py` saves `surge.json`, the P-ETSS surge ensemble (average and 10 to 90% range), at each update. If you add a tide gauge, add it to `COAST` in water.js and to `WANT` in surge.py. HEFS flow becomes river height through each gauge's NWPS rating table. Moon phases are calculated in water.js.

## Water supply page

`supply.html` shows rain, rivers, soil, wells and the Quabbin as ranks for the time of year, next to the official drought levels. `tools/supply.py` makes `supply.json` at every update from NOAA (ACIS), USGS, NASA SPoRT, mass.gov and the U.S. Drought Monitor. Long USGS records are read once a month and kept in `supply-history.json` on the website.

**Once a month:** add MWRA's Quabbin number for the 1st to the end of the newest year in `supply-reservoirs.json`. The page says when one is missing.

`supply-settings.json` holds the river gauges, rain cities, and the drought levels used when the state's page cannot be read.
