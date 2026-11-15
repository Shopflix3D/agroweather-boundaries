# AgroWeather Live administrative boundaries

Country-level files generated from **geoBoundaries gbOpen**.

The files represent different administrative units across countries; ADM2 does not always mean municipality. Some countries have no ADM2/ADM3.

The app reads `manifest.json`, `world/ADM0.geojson`, and `countries/{ISO3}/{ADM}.geojson` through raw.githubusercontent.com.

**Content:** `world/ADM0.geojson` (Poland and Taiwan from Natural Earth, public domain), and `countries/{ISO3}/ADM1|ADM2.geojson`. Levels ADM3+ are not distributed. Files are simplified with `tools/simplify_geojson.py` (maximum about 3 MB each).

**Attribution and licenses:** See `NOTICE.md` and `ATTRIBUTION.json` for each source, year and original license. Respect CC BY / CC BY-SA / ODbL and any additional obligations listed per layer. Geographic boundaries are for visualization and not an official legal reference.
