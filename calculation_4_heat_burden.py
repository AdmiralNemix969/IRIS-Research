# Optional pedestrian-weighted analysis after the radiative model. Use valid daylight rows with
# observed counter averages. PHB is the sum of interval flow multiplied by heat severity; PHSI
# divides this by the matching total flow. The existing severity formula has no upper cap and is
# preserved here.

import pandas as pd

# Read this CSV input into a DataFrame; preserve missing values for the later matching and
# validity rules.
data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_3_UTCI.csv")

# Restrict this optional pedestrian analysis to valid daytime rows with measured counter
# averages; keep nighttime in earlier thermal stages.
data=data[(data["is_daylight"]==1) & data["analysis_valid"] & data["pedestrian_average"].notna()].copy()


# Severity starts at zero at/below 26 C and rises linearly by one per 20 C. The existing code
# only clips the lower bound.
data["left_heat_severity"]=((data["left_UTCI_C"]-26)/20).clip(lower=0)
data["right_heat_severity"]=((data["right_UTCI_C"]-26)/20).clip(lower=0)
# Average the two sides with equal weight; no side-specific pedestrian distribution is modeled.
data["average_heat_severity"]=(data["left_heat_severity"] + data["right_heat_severity"]) / 2
# Multiply the already-quarter-hour flow estimate by severity. Do not multiply by another
# 0.25-hour factor.
data["PHB_interval"]=data["pedestrian_average"] * data["average_heat_severity"]


# Aggregate the named output statistics for each group, retaining group identifiers as ordinary
# columns.
total_heat=data.groupby("road_segment_id", as_index=False).agg(
    PHB=("PHB_interval", "sum"),
    pedestrian_total=("pedestrian_average", "sum"))
# Normalize summed heat burden by pedestrian flow over the same included intervals. A zero
# denominator remains an undefined result.
total_heat["PHSI"] = total_heat["PHB"] / total_heat["pedestrian_total"]
total_heat=total_heat[["road_segment_id", "pedestrian_total", "PHB", "PHSI"]]
# Put records in the stated key order; time matching and thermal history require consistent
# chronological ordering.
total_heat=total_heat.sort_values("PHB", ascending=False)
# Replace the old row labels with consecutive indices after restructuring the table.
total_heat=total_heat.reset_index(drop=True)


# Save the calculated table without a pandas index column. Streaming stages write the header
# only for the first road.
data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_4_heat_burden.csv",index=False)
# Save the calculated table without a pandas index column. Streaming stages write the header
# only for the first road.
total_heat.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\Total_heat.csv",index=False)