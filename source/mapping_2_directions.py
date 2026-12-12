# Attach the two opposite compass bearings to every road observation. 

import pandas as pd

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_1_pedestrians_roads.csv")
directions=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\road_directions.csv")

# Maps the road directions to the road segments
mapped=data.merge(
    directions[["road_segment_id", "bearing_deg", "opposite_bearing_deg"]],
    on="road_segment_id",
    how="left")

mapped.to_csv("data/processed/mapped_2_directions.csv", index=False)