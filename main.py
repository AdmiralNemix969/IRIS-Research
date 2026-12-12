import geopandas as geo
data=geo.read_file(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\road_segments_updated.geojson")
print(data.columns.to_list())
print(data[["segid", "seg_length"]].head(20))