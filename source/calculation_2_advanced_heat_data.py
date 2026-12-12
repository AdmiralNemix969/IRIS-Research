# Run the transient surface-temperature and longwave-exchange model for each road, then
# calculate pedestrian mean radiant temperature (MRT). 

from pathlib import Path
from radiative_model import calculate_radiant_temperature, read_roads


output=Path(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_2_radiant_temp.csv")
temporary=output.with_suffix(".csv.tmp")
first=True

for data in read_roads(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_1_street_solar.csv"):
    data=calculate_radiant_temperature(data)
    print("Radiant temperatures:",data.road_segment_id.iloc[0],
          "valid rows:", data.thermal_input_valid.sum(),
          "spin-up rows:", data.thermal_spinup.sum())
    data.to_csv(temporary,mode="w" if first else "a",header=first,index=False)
    first=False

if first:
    raise ValueError("No roads to process")

temporary.replace(output)