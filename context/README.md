# Context files

Everything around the rides, collected once in December 2026.

| Files | What | Source and licence |
| --- | --- | --- |
| `weather_*.parquet` | Hourly temperature, precipitation, snowfall, snow depth, wind, cloud cover and humidity at the centre of each city | [Open Meteo](https://open-meteo.com) historical weather, CC BY 4.0 |
| `osm_*.json.gz` | Streets with their cycling tags, places, buildings and water around the stands | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Open Database License 1.0. These files are a database derived from OpenStreetMap and stay under the same licence. |
| `dem_*.json.gz` | A coarse grid of heights | [Terrain tiles on AWS](https://registry.opendata.aws/terrain-tiles/), built from public elevation data |
| `hsl_stations.csv`, `hsl_gbfs.json.gz` | Positions of the stands in Helsinki and Espoo | Helsinki Region Transport (HSL), CC BY 4.0 |

`python -m bikelab.context oslo bergen --out context` downloads the files of some cities from this folder.
