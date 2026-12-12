# Calculate primary sunlight, multiple shortwave reflections and absorbed solar heat for all  canyon surfaces.

import pandas as pd
from pathlib import Path
from radiative_model import calculate_shortwave, read_roads

output=Path(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data/processed/calculation_1_street_solar.csv")
temporary=output.with_suffix(".csv.tmp") # Temporary file for error management
first=True # Flag for silent errors

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_10_thermal_timeline.csv",nrows=20)

print(data.to_string(index=False))

# Calculates shortwave radiation for each road

for data in read_roads(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data/processed/mapped_10_thermal_timeline.csv"): # imports main data
    data=calculate_shortwave(data)
    print("Shortwave radiation:",data.road_segment_id.iloc[0],len(data),"rows") # Calculates shortwave radiation
    data.to_csv(temporary,mode="w" if first else "a",header=first,index=False)
    first=False

# Ensures alert is raised if nothing was written to the temporrary file
if first:
    raise ValueError("No roads to process")

temporary.replace(output)
