# Averages building heights for the left & right of every road
# Forward is 70 or 340 degrees.

import pandas as pd

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_5_solar_angles.csv")
buildings=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\manual\building_heights.csv")

# For buildings on the left side
# Splits CSVs into a list so individual sensor IDs can be processed separately.
buildings["left_building_heights"]=buildings["left_building_heights"].str.split(",")
# Splits the heights into different rows
buildings=buildings.explode("left_building_heights", ignore_index=True)
# Converts height into numeric datatype
buildings["left_building_heights"]=pd.to_numeric(buildings["left_building_heights"])
# Orders the data by road segment & organizes it
buildings=buildings.sort_values("road_segment_id")
buildings=buildings.reset_index(drop=True)
# Averages building heights for every road
averages=buildings.groupby(["road_segment_id"], as_index=False)["left_building_heights"].mean()

# Maps average building height data with their respective roads
data=data.merge(
    averages,
    on=["road_segment_id"],
    how="left" )

# Same processing for buildings on the right side
buildings["right_building_heights"]=buildings["right_building_heights"].str.split(",")
buildings=buildings.explode("right_building_heights", ignore_index=True)
buildings["right_building_heights"]=pd.to_numeric(buildings["right_building_heights"])
buildings=buildings.sort_values("road_segment_id")
buildings=buildings.reset_index(drop=True)
averages=buildings.groupby(["road_segment_id"], as_index=False)["right_building_heights"].mean()

data=data.merge(
    averages,
    on=["road_segment_id"],
    how="left" )

# Transfers manual road direction data to the main data table
bearings=buildings[["road_segment_id", "bearing_deg", "opposite_bearing_deg"]]
bearings=bearings.drop_duplicates("road_segment_id")
data=data.drop(columns=["bearing_deg", "opposite_bearing_deg"])
data=data.merge(
    bearings,
    on=["road_segment_id"],
    how="left" )

# Orders the data chronologically & organizes it
data=data.sort_values(["road_segment_id", "datetime"])
data=data.reset_index(drop=True)

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_6_building_heights.csv", index=False)
