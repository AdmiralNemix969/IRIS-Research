# Translate actual and counterfactual MRT values into UTCI using the same air temperature,
# humidity and height-adjusted wind. Temperatures are in degrees Celsius, humidity in percent
# and wind in m/s. Keep unrounded UTCI for differences; invalid library results remain missing.

from pathlib import Path
from pythermalcomfort.models import utci
from radiative_model import read_roads
import pandas as pd


data=pd.read_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_2_radiant_temp.csv")

# Consolidate the loaded columns into contiguous blocks before adding UTCI columns.
# This changes memory layout only; it preserves all values, rows and column names.
data=data.copy()

offset=0.33

data["wind_sensor_height"]=data["microclimate"].map({
    "ICTMicroclimate-02":53,
    "ICTMicroclimate-03":53,
    "ICTMicroclimate-08":5.5})

# Corrects for differing wind speed measuring heights
data["wind_speed_10m"] = data["AverageWindSpeed"] * (10/data["wind_sensor_height"])**offset
data["wind_speed_10m"] = data["wind_speed_10m"].clip(lower=0.5)

# Calculates net UTCI

# Calculates left side utci
left=utci(
    tdb=data["AirTemperature_C"],
    tr=data["left_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)

# Calculates right side utci
right=utci(
    tdb=data["AirTemperature_C"],
    tr=data["right_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)

# Adds utci temp to the main data table
data["left_UTCI_C"]=left.utci
data["right_UTCI_C"]=right.utci

# Identifies net heat stress category
data["left_heat_stress"]=left.stress_category
data["right_heat_stress"]=right.stress_category

# Calculates shade contribution

# Calculates left side shade
left_unshaded=utci(
    tdb=data["AirTemperature_C"],
    tr=data["left_unshaded_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)

# Calculates right side shade
right_unshaded=utci(
    tdb=data["AirTemperature_C"],
    tr=data["right_unshaded_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)

# Adds shade contribution to the main data table
data["left_unshaded_UTCI_C"]=left_unshaded.utci
data["right_unshaded_UTCI_C"]=right_unshaded.utci

# Calculates change in utic & adds it to the table
data["left_shade_UTCI_reduction"] = (data["left_unshaded_UTCI_C"]- data["left_UTCI_C"])
data["right_shade_UTCI_reduction"] = (data["right_unshaded_UTCI_C"]- data["right_UTCI_C"])

# Calculates direct solar exposure (shortwave radiation) contribution
data["left_no_direct_shortwave_radiation"] = (data["left_shortwave_radiation"]- data["left_direct_radiation"])
data["right_no_direct_shortwave_radiation"] = (data["right_shortwave_radiation"]- data["right_direct_radiation"])

# Calculates left side no solar exposure
left_no_direct=utci(
    tdb=data["AirTemperature_C"],
    tr=data["left_no_direct_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)

# Calculates left side no solar exposure
right_no_direct=utci(
    tdb=data["AirTemperature_C"],
    tr=data["right_no_direct_MRT_C"],
    v=data["wind_speed_10m"],
    rh=data["RelativeHumidity"], round_output=False)


# Adds no solar exposure to the main data table
data["left_no_direct_UTCI_C"]=left_no_direct.utci
data["right_no_direct_UTCI_C"]=right_no_direct.utci

# Calculates change in utic & adds it to the table
data["left_direct_UTCI_increase"] = (data["left_UTCI_C"] - data["left_no_direct_UTCI_C"])
data["right_direct_UTCI_increase"] = (data["right_UTCI_C"] - data["right_no_direct_UTCI_C"])

data["utci_valid"]=data[["left_UTCI_C","right_UTCI_C"]].notna().all(axis=1)

# Calculates no radiative trapping utci for every road
for side in ["left","right"]:
    reference=utci(tdb=data["AirTemperature_C"],
                   tr=data[side+"_no_trapping_MRT_C"],
                   v=data["wind_speed_10m"],
                   rh=data["RelativeHumidity"],
                   round_output=False)
    # Also calculates change in UTCI
    data[side+"_no_trapping_UTCI_C"]=reference.utci
    data[side+"_trapping_UTCI_change"]=data[side+"_UTCI_C"]-data[side+"_no_trapping_UTCI_C"]

data["analysis_valid"]=data.thermal_input_valid & ~data.thermal_spinup & data.utci_valid
data["analysis_valid"] &= data[[s+suffix for s in ["left","right"] for suffix in ["_unshaded_UTCI_C","_no_direct_UTCI_C","_no_trapping_UTCI_C"]]].notna().all(axis=1)

# Save the UTCI values, comparison effects and validity flags for regime classification.
data.to_csv(r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_3_UTCI.csv",index=False)
