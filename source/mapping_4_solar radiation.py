# Join the city-level radiation time series to road timestamps. Radiation units are W/m2;
# direct_radiation is horizontal beam irradiance, whereas direct_normal_irradiance is measured
# normal to the solar beam. This stage keeps all hours and leaves unmatched data missing.

import pandas as pd


data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\pedestrian_consolidation.csv")
radiation=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\solar_radiation_2025.csv")

# Converts date & time to datetime datatype
data["datetime"]=pd.to_datetime(data["datetime"], utc=True)
radiation["datetime"]=pd.to_datetime(radiation["datetime"], utc=True)
# Orders tables chornologically
data=data.sort_values("datetime")
radiation=radiation.sort_values("datetime")

# Maps the nearest solar data to each time of the other  data
data=pd.merge_asof(
    data,
    radiation,
    on="datetime",
    direction="nearest",
    tolerance=pd.Timedelta(seconds=900))

# Sorts the table chronologically & organizes it
data=data.sort_values(["road_segment_id", "datetime"])
data=data.reset_index(drop=True)

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_4_solar_radiation.csv", index=False)
