# Assign each selected road to the nearest weather sensor=

import pandas as pd
import geopandas as geo
import math as m

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_2_directions.csv")
weather=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\microclimates_2025.csv")
roads=geo.read_file(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\road_segments.geojson")
selected_road_segments=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\manual\selected_road_segments.csv")

# Removes unecessary weather data & renames columns to ensure data integrity & consistency
weather=weather.drop(columns=["SensorLocation", "MaximumWindDirection", "MinimumWindSpeed", "MinimumWindDirection", "Noise"])
weather=weather.rename(columns={"LatLong":"Location"})

# Splits CSVs into a list so individual sensor IDs can be processed separately.
weather["Location"]=weather["Location"].str.split(",")
# Converts from Australian Time to UTC
weather["Time"] = (
    pd.to_datetime(weather["Time"], utc=True)
    .dt.tz_convert("Australia/Melbourne")
    .dt.tz_localize(None))
# Orders records chronologically
weather=weather.sort_values(["Device_id", "Time"])

# Merges Latitude & Longitude & Removes unecessary columns
roads["Location"] = roads[["latitude", "longitude"]].values.tolist()
roads=roads[[
    'segid',  'seg_length','Location', 
    'streetto', 'streetname', 
    'geo_shape', 'geo_point_2d', 'geometry']]

# Lists all weather sensors
microclimates=weather["Device_id"].unique()
microclimates=microclimates.tolist()

# Prepares for filtering out not-used roads
selected_roads=selected_road_segments["road_segment_id"].tolist()
all_roads=roads["segid"].tolist()
to_remove=[]

# Iterates through & removes unecessary road data
for road in all_roads:
    road=int(road)
    if road not in selected_roads:
        to_remove.append(str(road))
roads = roads.drop(roads[roads["segid"].isin(to_remove)].index)

# Organizes the Table.
roads = roads.reset_index(drop=True)
roads["microclimate"] = None


# Compares distances from every road to every sensor & selects the nearest sensor
for road in selected_roads:
    road_info=roads.loc[roads["segid"]==str(road), ["segid", "Location"]].values.tolist()
    road_lat = road_info[0][1][0]
    road_long = road_info[0][1][1]
    distances=[]

    for microclimate in microclimates:

        # Calculates the distance to each sensors & stores them
        unique_sensor=weather.loc[weather["Device_id"]==str(microclimate), ["Device_id", "Location"]].iloc[0].values.tolist()
        sensor_lat = unique_sensor[1][0]
        sensor_long = unique_sensor[1][1]
        dx=float(road_lat)-float(sensor_lat)
        dy=float(road_long)-float(sensor_long)
        distance=m.sqrt((dx)**2 + (dy)**2)
        distances.append(distance)

    # Choose the closest sensor and attach its device ID to this road.
    min_value=min(distances)
    index=distances.index(min_value)
    unique_sensor=microclimates[index]
    roads.loc[roads["segid"]==str(road), "microclimate"]=unique_sensor

# Transfers the closest sensor to mapped table
mapped=roads
mapped["segid"] = mapped["segid"].astype(int)
mapped=mapped.rename(columns={"segid":"road_segment_id"})

# Merges the calulated sensor allocation with the road segments
data=data.merge(
    mapped[["road_segment_id", "microclimate"]],
    on="road_segment_id",
    how="left")

data.to_csv("data/processed/mapped_3_weather_sensors.csv", index=False)