# Convert raw hourly pedestrian counts to four estimated 15-minute counts.
# The split assumes uniform pedestrians per 15 mins
# Local Melbourne clock times are converted to UTC before

import pandas as pd
data = pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\pedestrians_2025.csv")

# Converts Date to Date datatype
data["Sensing_Date"] = pd.to_datetime(
    data["Sensing_Date"],
    errors="coerce")

# Converts Time to Time datatype
data["HourDay"] = pd.to_timedelta(
        pd.to_numeric(
        data["HourDay"],
        errors="coerce"),
    unit="h")

#Converts pedestrian counts to numeric datatype
data["Total_of_Directions"] = pd.to_numeric(
    data["Total_of_Directions"],
    errors="coerce")

# Removes rows with missing data
data = data.dropna(
    subset=[
        "Location_ID",
        "Sensing_Date",
        "HourDay",
        "Total_of_Directions"])

# Combines date & time into one column and removes the 2 columns
data["datetime"] = (data["Sensing_Date"] + data["HourDay"])
data = data.drop(columns=["Sensing_Date", "HourDay"])

# Orders records chronologically & removes unecessary columns
data = data.sort_values(by=["Location_ID", "datetime"])
data = data[[
        "Location_ID",
        "datetime",
        "Sensor_Name",
        "Location",
        "Total_of_Directions"]]

# Duplicates & Extracts pedestrian data for processing
pedestrians_hourly = data[[
        "Location_ID",
        "datetime",
        "Total_of_Directions",
        "Sensor_Name",
        "Location"]].copy()

# Renames columns & orders chronologically
pedestrians_hourly = pedestrians_hourly.rename(columns={"Total_of_Directions": "pedestrian_count_hourly"})
pedestrians_hourly = pedestrians_hourly.sort_values(["Location_ID", "datetime"]).reset_index(drop=True)

# Splits each hour into 4x 15-min intervals
pedestrians_quarterly = pedestrians_hourly.loc[pedestrians_hourly.index.repeat(4)].copy()
pedestrians_quarterly["datetime"] = (
    pedestrians_quarterly["datetime"] 
    + pd.to_timedelta(
        pedestrians_quarterly.groupby(level=0).cumcount() 
        * 15,
        unit="m"))

# Averages quarterly pedestrian count from hourly
pedestrians_quarterly["pedestrian_count_15min"] = (pedestrians_quarterly["pedestrian_count_hourly"] / 4)

# Converts from Australian Time to UTC
pedestrians_quarterly["datetime"] = (
    pedestrians_quarterly["datetime"].dt.tz_localize(
        "Australia/Melbourne", ambiguous=False, nonexistent="NaT")
    .dt.tz_convert("UTC"))
# Drops the hourly data
pedestrians_quarterly = pedestrians_quarterly.drop(columns="pedestrian_count_hourly").reset_index(drop=True)

print(pedestrians_quarterly.head(20))

pedestrians_quarterly.to_csv("data/processed/pedestrians.csv", index=False)