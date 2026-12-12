# Latest update: replacement counters assigned

Per the user’s instruction, road 20095 now uses sensor 45 and road 21626 uses sensor 49. All 54 selected roads have at least one assigned counter. Both replacement sensors exist in the sensor GeoJSON and have readings in pedestrians_2025.csv: 45 has 8,400 date/hour records; 49 has 8,759, with first/last reading dates of 2025-01-01 and 2025-12-31 for both. This confirms data availability, not uninterrupted coverage or geometric containment. The mapping remains a two-column CSV and supports averages over up to four assigned counters. Earlier sections and the original audit CSV describe historical states.

---

# Latest update: unavailable counters removed

Road 20169 has been added to selected_road_segments.csv at its matching position in the mapping. Both files now contain the same 54 roads in the same order. Sensors 82, 83, 99, 158, 159 and 160 were removed from every mapping cell. Road 20156 now uses sensor 4; road 21622 now uses sensor 61. Roads 20095 (Little Collins Street between Russell Street and Swanston Street) and 21626 (Therry Street between Victoria Street and Elizabeth Street) remain listed with blank sensor cells, pending the user’s decision. No roads were deleted in this update. Hourly averaging remains blocked by these blank assignments. The mapping retains only its two ID columns. Earlier review sections and the audit CSV are historical snapshots.

---

# Current mapping format

The project mapping now contains only road_segment_id and pedestrian_sensor_id, as requested. The On_road column has been removed. All 54 road mappings and 87 sensor assignments retain their original order and grouping. Averaging accepts the two-column format and comma-separated sensor groups.

The user requested leaving the eight highlighted geometry cases unchanged: 20038/66, 20154/41, 20165/184, 20167/47, 20159/19, 20160/3, 20161/66 and 21618/187. The other five reviewed pairs (20212/72, 20112/53, 20082/1, 20053/19, 20005/30) have geometry result FALSE, as already recorded in pedestrian_mapping_audit.csv. With On_road removed there are no mapping flags left to correct, and no sensor assignments were changed. The audit CSV preserves the original declared flags as historical evidence.

The 20169 selection discrepancy and sensors without 2025 readings remain unresolved. The Downloads file is the older original; use data/manual/pedestrian_counter_mapping.csv.

---

# Original audit (before removal of On_road)

# Pedestrian mapping review

Only road 21643 (A'Beckett Street between Swanston Street and Elizabeth Street) was removed, because its sensor cell was empty. All other supplied assignments and On_road values are unchanged.

The cleaned mapping contains 54 road rows and 87 road/sensor pairs. The selected road list contains 53 roads. Road 20169 is present only in the mapping; it was not added or removed because that would correct an unresolved discrepancy. All 53 selected roads have an assigned counter, but two have no available counter data (see below).

## Definite consistency and data problems

- Road 20169 appears in the mapping but is absent from the selected road list.
- Sensors 82, 83, 99, 158, 159 and 160 exist in the sensor GeoJSON but have no records in the downloaded pedestrians_2025.csv. The sensor metadata labels all six Indoor.
- Road 20095 maps only to sensor 99; road 21626 maps only to 159, 158, 82 and 83. Both therefore have no usable 2025 counts. They remain because their cells are populated and the user requested errors be reported without correction.
- Road 20156 includes 99 alongside 4; road 21622 includes 160 alongside 61. These averages would use only one reporting sensor.

## On_road geometry discrepancies

Definition: the sensor point is inside or exactly on the boundary of the assigned road polygon. All points and polygons were checked in their source longitude/latitude coordinates with Shapely covers. Distances use WGS 84 / UTM zone 55S (EPSG:32755), in metres. No proximity tolerance was used to change a flag. Geometry precision and footpath boundaries can explain small offsets; a failed containment test does not by itself prove an unsuitable pedestrian proxy.

| Road | Sensor | Supplied | Geometry result | Distance outside polygon (m) | Context |
|---|---|---|---|---:|---|
| 20212 | 72 | TRUE | FALSE | 3.30 | Nearest polygon: 20212. |
| 20112 | 53 | TRUE | FALSE | 1.12 | Nearest polygon: 20112. |
| 20082 | 1 | TRUE | FALSE | 3.18 | Nearest polygon: 20082. |
| 20053 | 19 | TRUE | FALSE | 3.35 | Nearest polygon: 20053. |
| 20005 | 30 | TRUE | FALSE | 5.12 | Nearest polygon: 20284. |
| 20038 | 66 | TRUE | FALSE | 1.46 | Inside road 20160. |
| 20154 | 41 | TRUE | FALSE | <0.01 | Boundary precision case; review before changing. |
| 20165 | 184 | FALSE | TRUE | 0 (inside) | Sensor is inside this road. |
| 20167 | 47 | TRUE | FALSE | 0.01 | Boundary precision case; review before changing. |
| 20159 | 19 | TRUE | FALSE | 18.42 | Nearest polygon: 20053. |
| 20160 | 3 | TRUE | FALSE | <0.01 | Boundary precision case; review before changing. |
| 20161 | 66 | TRUE | FALSE | 10.29 | Inside road 20160. |
| 21618 | 187 | TRUE | FALSE | 2.77 | Inside road 20020. |

There are 13 pair-level discrepancies. Three (20154/41, 20167/47, 20160/3) are at or below 0.01 m from the boundary after rounding; treat these as precision-sensitive. Sensor 66 is inside road 20160, rather than the assigned TRUE roads 20038 and 20161. Sensor 187 is inside road 20020 rather than the assigned TRUE road 21618. Sensor 19 is 18.42 m outside road 20159 and closest to road 20053.

Rows 20082 (sensors 1,2) and 20165 (184,84) contain mixed geometric On_road results, so one shared boolean cannot describe both sensors under the strict definition. These rows are unchanged.

## Counters with no 2025 data

| Road | Sensor | Sensor description |
|---|---|---|
| 20095 | 99 | Town Hall Visitor Centre |
| 21622 | 160 | City Baths, 420 Swanston Street - Main Entry |
| 21626 | 159 | 516 Elizabeth Street |
| 21626 | 158 | 514 Elizabeth Street |
| 21626 | 82 | 512 Elizabeth Street |
| 21626 | 83 | 510 Elizabeth Street |
| 20156 | 99 | Town Hall Visitor Centre |

## Coverage and interpretation

All referenced road IDs and sensor IDs exist in the supplied GeoJSON files and the audited road geometries are usable. No repeated sensor within a road row, duplicate mapping road, invalid mapped pedestrian count, or duplicate mapped sensor/date/hour was found.

FALSE rows are explicitly assigned off-road proxies, so being outside the polygon is expected and is not automatically an error. Geometry confirms location, not whether a proxy represents pedestrian flow on the target road. Reused proxy sensors also make estimated road series dependent; do not interpret their sum as independent observed pedestrians. Indoor entrances measure different activity from an outdoor footpath even if the point falls inside a road polygon.

| Sensor | First 2025 reading | Last 2025 reading | Available date/hour labels |
|---|---|---|---:|
| 1 | 2025-01-01 | 2025-11-10 | 7517 |
| 118 | 2025-01-01 | 2025-12-31 | 7444 |
| 181 | 2025-03-26 | 2025-12-31 | 6734 |
| 184 | 2025-06-28 | 2025-12-31 | 4477 |
| 185 | 2025-06-28 | 2025-12-31 | 4460 |
| 187 | 2025-10-18 | 2025-12-31 | 1762 |
| 188 | 2025-10-17 | 2025-12-31 | 1428 |

All sensor-level dates and coverage counts are in pedestrian_mapping_audit.csv. Source dates and hours are local labels without explicit timezone offsets; coverage counts are not proof of continuous elapsed-hour availability across daylight-saving changes.

## Averaging implementation

source/pedestrian_counts.py accepts quoted comma-separated IDs, including four counters, and separate rows per counter. For each road/date/hour it takes the arithmetic mean of available Total_of_Directions values. On_road FALSE does not exclude intentionally assigned proxies. Zero is valid; missing readings are excluded. If all readings are missing the mean is blank. Output includes sensors_reporting, sensors_expected, coverage_fraction and complete_coverage. It rejects duplicate sensor/hour records and mismatched road lists rather than silently dropping or adding roads. Therefore the current 20169 discrepancy must be resolved before the default full production run succeeds. No final model time series was generated from the unresolved mapping.

Automated checks cover four-counter averaging, genuine zero, partially missing and entirely missing hours, duplicate sensor/hour rejection, CSV parsing and mismatched selections.

A diagnostic pass over the full 2025 input also succeeded without saving a production time series. A four-counter spot check for road 20146 at 2025-01-01 hour 0 used counts 63, 239, 1483 and 1393 and returned 794.5, matching an independent calculation. The diagnostic included all supplied mapping rows, including the unresolved 20169, solely to test averaging. Original CSVs were backed up before applying the requested removal.

After resolving the mapping discrepancies, run `python source/pedestrian_counts.py` from the IRIS directory. No third-party Python packages are required for averaging. Run the regression checks with `python -m unittest discover -s tests`. The output file is created exclusively and is not silently overwritten.

## Method references

- [Shapely covers](https://shapely.readthedocs.io/en/stable/reference/shapely.covers.html) — includes points on the polygon boundary.
- [pyproj coordinate transformations](https://pyproj4.github.io/pyproj/stable/api/transformer.html) — distance projection uses longitude/latitude axis order explicitly.

Sources: the supplied mapping in Downloads and the project's selected_road_segments.csv, road_segments.geojson, pedestrian_sensors.geojson and pedestrians_2025.csv. Raw files were not edited.
