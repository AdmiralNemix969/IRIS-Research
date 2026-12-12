# Match each pedestrian row to a nearby-in-time reading from its assigned weather sensor. UTC
# makes clock changes unambiguous. Both day and night are kept; unmatched readings remain
# missing. The independent thermal timeline later rebuilds weather coverage from raw
# measurements.

import pandas as pd

data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\mapped_3_weather_sensors.csv")
weather=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\raw\microclimates_2025.csv")

# Converts date & time to datetime datatype 
data["datetime"] = pd.to_datetime(data["datetime"], utc=True)

# Renames the columns & converts date & time to datetime datatype & 
weather=weather.rename(columns={"Time":"datetime"})
weather["datetime"] = pd.to_datetime(weather["datetime"], utc=True)

# Removes duplicate rows, & orders the table
weather=weather.drop_duplicates(subset=["Device_id", "datetime"], keep="first")
weather=weather.sort_values(["Device_id", "datetime"])
weather=weather.reset_index(drop=True)

# Align column names with the names expected by the downstream joins and calculations.
weather=weather.rename(columns={"Device_id":"microclimate"})
weather=weather[[
    "microclimate","datetime",
    "AverageWindDirection","AverageWindSpeed",
    "AirTemperature","RelativeHumidity","AtmosphericPressure"]]

# Orders both tables chronologically
data=data.sort_values("datetime")
weather=weather.sort_values("datetime")

# Mappes the weather data to the weather sensors & respective road segment 
data=pd.merge_asof(data, weather,
    on="datetime", by="microclimate",
    direction="nearest",
    tolerance=pd.Timedelta(seconds=900))

# Orders the data chronologically
data=data.sort_values(["road_segment_id", "datetime"])

data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\weather_data_added.csv", index=False)
