# Licensing notice

The boundary files in this repository (`world/`, `countries/`) are derived from **geoBoundaries gbOpen** (https://www.geoboundaries.org/), simplified for display in the AgroWeather Live app.

gbOpen combines layers from many official and open sources. **Each layer keeps its own license**, listed with source and year in [`ATTRIBUTION.json`](ATTRIBUTION.json). The licenses present include CC BY 2.5/3.0/4.0, CC BY 3.0 IGO, CC BY-SA 2.0/3.0/4.0, ODbL 1.0, CC0 / public domain and several national open-data licenses.

- Attribution to geoBoundaries and to the original source of each layer is required.
- Layers under **ODbL 1.0** and **CC BY-SA** are adapted (simplified) here and are shared in this public repository under the same license as the original layer.
- Boundaries are for visualization only and are not an official legal reference.
- Please cite: Runfola, D. et al. (2020) geoBoundaries: A global database of political administrative boundaries. PLoS ONE 15(4): e0231866.

## What this repository contains

- `world/ADM0.geojson`: country outlines from geoBoundaries gbOpen, except **Poland and Taiwan**, which come from **Natural Earth** (public domain) because their gbOpen ADM0 layers carry unclear terms.
- `countries/{ISO3}/ADM1|ADM2.geojson`: first- and second-level units used by the app, simplified for mobile download.
- A few country ADM0 files remain for reference. Levels ADM3 and finer are not distributed.
- Layers whose redistribution terms are limited to specific permissions or are unclear for commercial use were removed: POL ADM0 ("Other – Humanitarian"), TWN ADM0 (Pixabay License), OMN ADM2, and SLB/TUV/VUT ADM3 ("Direct Permission").
- Layers under national licenses (for example swisstopo, Datenlizenz Deutschland 2.0, INE Spain, KOGL, Singapore OGL, OGL v3, Etalab) allow reuse with attribution; the exact source is in `ATTRIBUTION.json`.
