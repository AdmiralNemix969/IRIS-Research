# Constructs an urban canyon cross-section 
# Calculates diffuse surface view factors for every road. T
# he five material surfaces plus the sky opening form the enclosure. Actual material constants are used in radiative_model.py.

import pandas as pd
import numpy as np


data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_8_footpath_widths.csv")



# Extracts necessary road geometry data
roads=data[[
    "road_segment_id","street_width","footpath_width",
    "left_building_heights","right_building_heights"
    ]].drop_duplicates("road_segment_id").copy()

# Finds purely asphalt (road) width
roads["road_width"] = roads["street_width"]- 2 * roads["footpath_width"]
roads["mean_building_height"] = (roads["left_building_heights"] + roads["right_building_heights"]) / 2
# Calculates mean-height/width canyon ratio
roads["canyon_aspect_ratio"] = roads["mean_building_height"] / roads["street_width"]

#Function to calculate distance between two points in the cross-section in meters
def distance(p1,p2):
    d = np.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2)
    return d

# Function to apply the crossed-string relation for two line segments for infinitely long diffuse surfaces. 
# The absolute difference between endpoint-pair distances, 
# divided by twice the emitting segment length, 
# is its view factor to the receiving segment.

def view_factor(surface_1, surface_2):

    A, B = surface_1
    C, D = surface_2

    length_1 = distance(A, B)

    pair_1 = distance(A, C) + distance(B, D)
    pair_2 = distance(A, D) + distance(B, C)

    F = abs(pair_1 - pair_2) / (2 * length_1)

    return F

# Function to creates a structure of walls, footpaths, road and sky opening of every road. 
# Calculate every ordered pair of view factors; a flat surface cannot see itself. 
# Stores names that the sharedradiation solver reads later.
def calculate_view_factors(row):
    W=row["street_width"]
    fp=row["footpath_width"]
    HL=row["left_building_heights"]
    HR=row["right_building_heights"]

    left_wall=((0,0),(0,HL))
    left_footpath=((0,0),(fp,0))
    road=((fp,0),(W-fp,0))
    right_footpath=((W-fp,0),(W,0))
    right_wall=((W,0),(W,HR))
    # Close the cross-section between the two building tops
    sky=((0,HL),(W,HR))

    surfaces={
    "left_wall":left_wall,
    "left_footpath":left_footpath,
    "road":road,
    "right_footpath":right_footpath,
    "right_wall":right_wall,
    "sky":sky}

    results={}
    names=list(surfaces.keys())

    for source in names:
        for target in names:
            # A flat segment has zero self-view in this idealized diffuse enclosure.
            if source==target:
                F=0.0
            else:
                F=view_factor(surfaces[source],surfaces[target])
            
            results["F_"+source+"_to_"+target]=F
    
    return pd.Series(results)

# Calls the function to calculate the SVF for every road segment
view_factors=roads.apply(calculate_view_factors,axis=1)
# Maps the sky view factor for every road segment
roads=pd.concat([roads,view_factors],axis=1)

# Merges sky view factor for every road segment with the main data

data=data.merge(
    roads,
    on=[
        "road_segment_id",
        "street_width",
        "footpath_width",
        "left_building_heights",
        "right_building_heights"
    ],
    how="left"
)

print(data.columns.to_list())

# Save the calculated table without a pandas index column. Streaming stages write the header
# only for the first road.
data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_9_radiative_trapping.csv",index=False)