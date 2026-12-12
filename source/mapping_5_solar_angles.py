# Calculate solar elevation and azimuth separately for each road using pvlib and the road
# coordinates. Elevation is degrees above the horizon; azimuth is clockwise from north. The
# daylight flag records positive elevation without deleting nighttime rows.

import pandas as pd
from pvlib.solarposition import get_solarposition

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_4_solar_radiation.csv")

# Converts datetime & angles into datetime & float datatypes respectively
data["datetime"]=pd.to_datetime(data["datetime"], utc=True)
data["sun_elevation_deg"]=float("nan")
data["sun_azimuth_deg"]=float("nan")

# Groups data by road segment.
# Iterates through each to calculate the solar azimuth & elevation based on GPS coordinates
for road_id, road in data.groupby("road_segment_id"):
    times=pd.DatetimeIndex(road["datetime"]).tz_convert("Australia/Melbourne")
    position=get_solarposition(
        time=times,
        latitude=road["latitude"].iloc[0],
        longitude=road["longitude"].iloc[0])
    data.loc[road.index, "sun_elevation_deg"]=position["elevation"].to_numpy()
    data.loc[road.index, "sun_azimuth_deg"]=position["azimuth"].to_numpy()

# For every time period, checks if sun is up or not
data["is_daylight"]=(data["sun_elevation_deg"]>0).astype(bool)

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_5_solar_angles.csv", index=False)
