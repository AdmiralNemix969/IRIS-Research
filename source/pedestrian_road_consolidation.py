# Calculate average pedestrian numbers across multiple sensors.
# Also removes duplicates

import pandas as pd
import geopandas as geo

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\weather_data_added.csv")
roads=geo.read_file(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\road_segments.geojson")

# Extracts necessary road data & orders by roag segment
roads=roads[["segid", "latitude", "longitude"]]
roads=roads.sort_values("segid")


# Takes the average across all pedestrian counters for evey road segement at every time
averages=data.groupby(["road_segment_id", "datetime"], as_index=False)["pedestrian_count"].mean()
# Renames the columns to ensure data integrity & consistency
averages=averages.rename(columns={"pedestrian_count":"pedestrian_average"})
# Mapps the average pedestrian counts with the main data
data=data.merge(
    averages,
    on=["road_segment_id", "datetime"],
    how="left")

# Removes unecessary columns
data=data.drop(columns=["pedestrian_count", "Sensor_ID", "Location"])
# Removes duplicate rows (if there were multiple sensors for one road)
data=data.drop_duplicates(subset=["road_segment_id", "datetime"])
# Orders the roads data table by road
roads=roads.sort_values("segid")
roads["segid"]=roads["segid"].astype(int)

# Maps average pedestrian counts onto the road segments
data=data.merge(
    roads,
    left_on=["road_segment_id"],
    right_on=["segid"],
    how="left")

# Removes unecessary columns
data=data[
    ['road_segment_id', 'datetime', 'pedestrian_average',
     'latitude', 'longitude', 
     'bearing_deg', 'opposite_bearing_deg', 
     'microclimate', 'AverageWindDirection', 'AverageWindSpeed', 'AirTemperature', 'RelativeHumidity', 'AtmosphericPressure']]

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\pedestrian_consolidation.csv", index=False)
