# Print coverage of the final heat-burden table by road. The first/last timestamps and unique
# interval count describe retained observations; they do not establish complete raw weather
# coverage.

import pandas as pd

# Read this CSV input into a DataFrame; preserve missing values for the later matching and
# validity rules.
data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_4_heat_burden.csv")
# Parse the date/time values before sorting, subtracting or grouping them.
data["datetime"]=pd.to_datetime(data["datetime"])

# Summarize retained time coverage per road without counting the same timestamp more than once.
coverage=data.groupby("road_segment_id", as_index=False).agg(
    first_datetime=("datetime", "min"), last_datetime=("datetime", "max"),
    recorded_intervals=("datetime", "nunique"))

print(coverage)