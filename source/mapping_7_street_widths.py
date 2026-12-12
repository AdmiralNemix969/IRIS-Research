# Maps full street width for every road

import pandas as pd

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_6_building_heights.csv")
streets=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\street_widths.csv")

# Maps the width to their respective road segment
data=data.merge(
    streets,
    on="road_segment_id",
    how="left",)

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_7_street_widths.csv", index=False)