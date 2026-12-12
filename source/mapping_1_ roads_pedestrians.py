# Expand the manual road-to-counter mapping and attach every available counter observation.
# Individual sensor readings; consolidation calculates their mean later.

import pandas as pd
pedestrians = pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\pedestrians.csv")
mapping = pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\manual\pedestrian_road_mapping.csv")


# Split the CSV text of sensor IDs into different rows & converted to integers for separate processing.
mapping["pedestrian_sensor_id"]=mapping["pedestrian_sensor_id"].str.split(",")
mapping=mapping.explode("pedestrian_sensor_id", ignore_index=True)
mapping["pedestrian_sensor_id"] = mapping["pedestrian_sensor_id"].str.strip().astype(int)

# Renames columns for consistency and data integrity & removes unecessary columns
mapping=mapping.rename(columns={"pedestrian_sensor_id":"Sensor_ID"})
pedestrians=pedestrians.rename(columns={"Location_ID":"Sensor_ID", "pedestrian_count_15min":"pedestrian_count"})
pedestrians=pedestrians.drop(columns="Sensor_Name")

# Maps the sensor pedestrian data onto the respective roads
mapping = mapping.merge(
    pedestrians[["Sensor_ID", "datetime", "Location", "pedestrian_count"]],
    left_on="Sensor_ID",
    right_on=("Sensor_ID"),
    how="left")

mapping.to_csv("data/processed/mapped_1_pedestrians_roads.csv", index=False)