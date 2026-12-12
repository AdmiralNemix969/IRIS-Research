# Create a complete 2025 thermal timeline independent of pedestrian-counter availability.
# Keep 15-minute rows overnight and across daylight-saving changes. Missing pedestrian counts
# stay missing; weather/radiation interpolation and quality flags are handled by the shared
# helper.

import pandas as pd
from pathlib import Path
from radiative_model import build_thermal_timeline

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data/processed/mapped_9_radiative_trapping.csv")
weather=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data/raw/microclimates_2025.csv")
radiation=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data/raw/solar_radiation_2025.csv")

print("Mapping 9 roads:",data["road_segment_id"].nunique())
print("Mapping 9 IDs:",sorted(data["road_segment_id"].unique()))

# Selects the entire year & converts to UTC
times=pd.date_range("2025-01-01","2026-01-01",freq="15min",tz="Australia/Melbourne",inclusive="left").tz_convert("UTC")

# Chooses the final CSV destination for this stage; downstream scripts read this exact file.
output=Path(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_10_thermal_timeline.csv")
temporary=output.with_suffix(".csv.tmp") # Temporary file for error management
first=True # Flag for silent errors

for road in build_thermal_timeline(data,weather,radiation,times): # Applies thermal timeline over all the data
    road.to_csv(temporary,mode="w" if first else "a",header=first,index=False) # writes the timeline to the temporary CSV
    first=False # Flag if the construciton & writing was successful
    print("Thermal timeline:",road.road_segment_id.iloc[0],len(road),"rows")

# Ensures alert is raised if nothing was written to the temporrary file
if first:
    raise ValueError("No roads to process")

# Only overwrites the actual CSV once everything is done
temporary.replace(output) 
