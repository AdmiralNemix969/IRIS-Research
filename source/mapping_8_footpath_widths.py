# Maps footpath width for every road. 
# Places pedestrians halfway across each footpath

import pandas as pd

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_7_street_widths.csv")
footpaths=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\manual\footpath_widths.csv")

# Assumes equal footpath width on each side of the road & removes
footpaths["footpath_width"] = footpaths["left_footpath_width_m"]
footpaths=footpaths.drop(columns=["left_footpath_width_m", "right_footpath_width_m"])

# Maps footpath data with their respective road segments
data=data.merge(
    footpaths[["road_segment_id", "footpath_width"]],
    on="road_segment_id",
    how="left")

# Places each pedestrian in the middle of each footpath
data["left_pedestrian_x"] = data["footpath_width"] / 2
data["right_pedestrian_x"] = (data["street_width"] - data["footpath_width"] / 2)

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_8_footpath_widths.csv",index=False)
