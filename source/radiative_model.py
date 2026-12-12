# Shared geometry, radiation, transient conduction and timeline calculations. SW means shortwave
# solar radiation; LW means longwave thermal radiation. F contains dimensionless view factors, E
# is primary irradiance, J is outgoing radiosity and G is incoming irradiation. Flux units are
# W/m2. Kelvin is used inside Stefan-Boltzmann and conduction calculations; exported
# temperatures are Celsius. This cleanup preserves all numerical assumptions and equations.

import numpy as np
import pandas as pd
from numba import njit

# Fix the shared order of all matrix columns and property arrays; changing it would mix
# materials and surfaces.
surface_names=["left_wall", "left_footpath", "road", "right_footpath", "right_wall"]
# Fraction of incident SW reflected by each surface: walls 0.30, bluestone 0.20 and asphalt
# 0.12.
surface_albedos=np.array([0.30,0.20,0.12,0.20,0.30])
# LW emissivity/absorptivity of each gray opaque surface: walls 0.88 and both ground materials
# 0.90.
surface_emissivities=np.array([0.88,0.90,0.90,0.90,0.88])
# Thermal conductivity k in W/(m K); it sets how readily heat moves through each material.
surface_conductivities=np.array([0.342,2.10,1.50,2.10,0.342])
# Volumetric heat capacity Cv in J/(m3 K); it sets the stored energy per volume per degree.
surface_heat_capacities=np.array([0.9035e6,2.3585e6,1.8816e6,2.3585e6,0.9035e6])
# Stefan-Boltzmann constant in W/(m2 K4); all temperatures raised to the fourth power must be
# Kelvin.
sigma=5.670374419e-8
# Length of a forcing/output interval in seconds: 900 seconds is 15 minutes.
dt=900
# Depth of the modeled material slab in metres. The bottom is insulated, not held at air
# temperature.
depth=0.50
# Depth spacing in metres. Together with diffusivity and substep duration, this controls
# numerical stability.
dz=0.05
# Requested maximum duration of each explicit conduction update; several updates fit within each
# forcing interval.
substep_seconds=30
# Exclude this many valid days after each initialization/restart from analysis while the
# arbitrary initial profile adjusts.
spinup_days=7
# Height of the representative radiation-receiving point above the ground, in metres.
pedestrian_height=1.1
# Prototype assumptions: convection only; radiation is calculated separately.
# Prototype convection-only coefficient h in W/(m2 K). LW exchange is calculated separately,
# avoiding double-counting radiation.
convection_coefficient=10.0
# Bottom boundary is insulated. Initial temperature is the first valid air temperature.
# Review these assumptions and run sensitivity tests before drawing research conclusions.

# Read the five-by-five material-surface matrix and each surface sky fraction in a fixed order.
# Check finite geometry, positive surface lengths, enclosure closure and reciprocity A_i F_ij =
# A_j F_ji. Surface lengths act as areas per unit street length.
def get_view_factors(row):
    # F[i,j] is the fraction leaving material surface i that reaches material surface j; the sky
    # is stored separately.
    F=np.array([[row["F_"+a+"_to_"+b] for b in surface_names] for a in surface_names],dtype=float)
    sky=np.array([row["F_"+a+"_to_sky"] for a in surface_names],dtype=float)
    # Use wall heights and ground-strip widths as areas per unit street length for the
    # reciprocity check.
    areas=np.array([row.left_building_heights,row.footpath_width,row.street_width-2*row.footpath_width,row.footpath_width,row.right_building_heights])
    if not np.isfinite(F).all() or not np.isfinite(sky).all() or (areas<=0).any():
        raise ValueError("Invalid canyon geometry or view factors")
    if (F<0).any() or (sky<0).any() or not np.allclose(F.sum(axis=1)+sky,1,atol=1e-8):
        raise ValueError("Surface/sky view factors must be nonnegative and sum to one")
    if not np.allclose(areas[:,None]*F,(areas[:,None]*F).T,atol=1e-7):
        raise ValueError("View-factor reciprocity failed")
    return F,sky

# Solve all orders of diffuse shortwave reflection together: (I - R F) J = R E. Each row of E is
# one timestamp; columns follow surface_names. Return reflected radiosity J, total incident G =
# E + F J, and absorbed heat (1 - albedo) G.
def shortwave_exchange(E,F):
    # Put surface albedos on the diagonal, so matrix multiplication scales each receiving
    # surface by its own reflectivity.
    R=np.diag(surface_albedos)
    # Solve once for the reflection operator; its inverse accounts for repeated bounces without
    # an arbitrary bounce cutoff.
    M=np.linalg.solve(np.eye(5)-R@F,R)
    # Apply the operator to every timestamp. The transpose converts the column-vector equation
    # to a table with time on rows.
    J=E@M.T
    # Add primary illumination to the reflected radiation arriving from all other material
    # surfaces.
    G=E+J@F.T
    # The fraction not reflected is absorbed by these opaque surfaces and becomes a thermal
    # boundary heat input.
    absorbed=G*(1-surface_albedos)
    return J,G,absorbed

# Use the angular span of each infinite surface as a full-sphere isotropic weighting at the
# pedestrian point. Return five material-surface weights and one sky weight. This approximates
# diffuse/longwave reception; the direct-beam projected-area factor is separate.
def pedestrian_view_factors(row,x):
    W=row.street_width
    fp=row.footpath_width
    HL=row.left_building_heights
    HR=row.right_building_heights
    p=np.array([x,pedestrian_height])
    # Walk around the canyon boundary in surface order; the final edge closes the sky opening
    # between the two wall tops.
    vertices=np.array([[0,HL],[0,0],[fp,0],[W-fp,0],[W,0],[W,HR]])
    if not (0<x<W and 0<pedestrian_height<min(HL,HR)):
        raise ValueError("Pedestrian reference point must be inside the canyon")
    weights=[]
    for a,b in zip(vertices,np.roll(vertices,-1,axis=0)):
        u=a-p
        v=b-p
        # atan2 of cross-product magnitude and dot product gives the visible angular span
        # without an arccos rounding problem.
        angle=np.arctan2(abs(u[0]*v[1]-u[1]*v[0]),np.dot(u,v))
        weights.append(angle/(2*np.pi))
    weights=np.array(weights)
    if not np.isclose(weights.sum(),1,atol=1e-9):
        raise ValueError("Pedestrian view factors do not sum to one")
    # Isotropic point/spherical weighting for diffuse SW and LW; separate standing-person beam factor.
    return weights[:5],weights[5]

# Estimate downward clear-sky LW irradiance from air temperature and relative humidity. Vapour
# pressure is in hPa for this empirical formula; temperature is converted to Kelvin. Clipping
# sky emissivity to 0..1 keeps it physically bounded, but does not add cloud effects.
def sky_longwave(air,rh):
    Tk=air+273.15
    # Multiply saturation vapour pressure by relative humidity/100 to estimate actual vapour
    # pressure in hPa.
    vapour=6.112*np.exp(17.67*air/(air+243.5))*rh/100
    emissivity=np.clip(1.24*(vapour/Tk)**(1/7),0,1)
    return emissivity*sigma*Tk**4

# Advance five depth-temperature profiles with explicit finite-volume conduction. Each outer
# timestep uses fixed meteorological forcing; smaller inner steps control numerical stability.
# Half-size boundary cells account for the surface heat input and insulated bottom. Missing
# forcing interrupts thermal history and starts a new spin-up period when valid forcing resumes.
@njit(cache=True)
def integrate_temperatures(air,sky_lw,absorbed,F,sky,eps,k,Cv,step,spacing,nodes,substeps,h,warmup):
    n=len(air)
    temperatures=np.full((n,5),np.nan)
    radiosity=np.full((n,5),np.nan)
    residual=np.full((n,5),np.nan)
    warming=np.ones(n,dtype=np.bool_)
    # Precompute the gray-surface LW exchange operator because emissivities and geometry are
    # constant for this road.
    inverse=np.linalg.inv(np.eye(5)-np.diag(1-eps)@F)
    # Store absolute temperature in a five-surface by depth-node array. Values become physically
    # meaningful on initialization.
    profile=np.zeros((5,nodes))
    # Track whether a continuous valid thermal history is available; gaps force reinitialization
    # rather than a hidden time jump.
    active=False
    # Count consecutive valid forcing intervals since initialization to determine the spin-up
    # mask.
    age=0
    # Divide the 900-second forcing interval into equal explicit integration steps.
    small_dt=step/substeps
    for t in range(n):
        valid=np.isfinite(air[t]) and np.isfinite(sky_lw[t])
        for s in range(5):
            valid=valid and np.isfinite(absorbed[t,s])
        # Leave this interval missing and discard the active thermal history. The next valid
        # interval reinitializes rather than skipping elapsed time.
        if not valid:
            # Track whether a continuous valid thermal history is available; gaps force
            # reinitialization rather than a hidden time jump.
            active=False
            # Count consecutive valid forcing intervals since initialization to determine the
            # spin-up mask.
            age=0
            continue
        # Initialize every depth at the current air temperature when starting or recovering from
        # a forcing gap.
        if not active:
            profile[:,:]=air[t]+273.15
            # Track whether a continuous valid thermal history is available; gaps force
            # reinitialization rather than a hidden time jump.
            active=True
        # Mark initial/restarted intervals until the configured uninterrupted warm-up duration
        # has elapsed.
        warming[t]=age<warmup
        # Record the surface state at the start of this interval, before advancing through its
        # forcing.
        temperatures[t,:]=profile[:,0]-273.15
        radiosity[t,:]=inverse@(eps*sigma*profile[:,0]**4+(1-eps)*sky*sky_lw[t])
        # Save the pre-step profile so the total stored-energy change can be checked after the
        # interval.
        old=profile.copy()
        # Accumulate boundary heat input over substeps in J/m2 for each material surface.
        supplied=np.zeros(5)
        for sub in range(substeps):
            # Combine emitted thermal radiation and reflected incoming LW by solving the coupled
            # gray-surface equation at the current temperatures.
            J=inverse@(eps*sigma*profile[:,0]**4+(1-eps)*sky*sky_lw[t])
            # Incident LW includes view-weighted radiation from the other surfaces and the
            # visible sky.
            G=F@J+sky*sky_lw[t]
            # Net heat into the surface equals absorbed SW plus incoming-minus-outgoing LW plus
            # sensible heat from the air.
            flux=absorbed[t,:]+G-J+h*(air[t]+273.15-profile[:,0])
            # Update into a separate array so every node uses temperatures from the same old
            # substep, as required by an explicit scheme.
            new=profile.copy()
            for s in range(5):
                # The Fourier number k*dt/(Cv*dz^2) weights conductive exchange with adjacent
                # depth nodes.
                Fo=k[s]*small_dt/(Cv[s]*spacing**2)
                # The exposed node represents half a depth cell, hence the factors of two on
                # conduction and imposed surface flux.
                new[s,0]=profile[s,0]+2*Fo*(profile[s,1]-profile[s,0])+2*small_dt*flux[s]/(Cv[s]*spacing)
                for j in range(1,nodes-1):
                    # Apply the centred second spatial difference for each interior depth node.
                    new[s,j]=profile[s,j]+Fo*(profile[s,j-1]-2*profile[s,j]+profile[s,j+1])
                # Mirror the adjacent temperature gradient at the bottom to impose zero flux
                # through the insulated boundary.
                new[s,-1]=profile[s,-1]+2*Fo*(profile[s,-2]-profile[s,-1])
                supplied[s]+=small_dt*flux[s]
            # Store absolute temperature in a five-surface by depth-node array. Values become
            # physically meaningful on initialization.
            profile=new
            # Stop on numerical failure or temperatures outside the broad 150..450 K guard;
            # never silently clip an unstable simulation.
            if not np.isfinite(profile).all() or profile.min()<150 or profile.max()>450:
                raise ValueError("Thermal integration left its physical/numerical bounds")
        for s in range(5):
            # Integrate the temperature change through depth with half weights at the boundary
            # nodes, matching their half-cell volumes.
            change=0.5*(profile[s,0]-old[s,0])+0.5*(profile[s,-1]-old[s,-1])
            for j in range(1,nodes-1):
                # Integrate the temperature change through depth with half weights at the
                # boundary nodes, matching their half-cell volumes.
                change+=profile[s,j]-old[s,j]
            # Compare stored sensible-energy change with integrated boundary heat. Dividing by
            # the interval length returns an error in W/m2.
            residual[t,s]=(Cv[s]*spacing*change-supplied[s])/step
        # Count consecutive valid forcing intervals since initialization to determine the spin-
        # up mask.
        age+=1
    return temperatures,radiosity,residual,warming

# Prepare the conduction grid and substep count, check a conservative surface-boundary stability
# bound, then call the compiled integrator. Material properties use the same five-surface order
# as radiation matrices. Return temperatures, LW radiosity, energy residuals and spin-up flags.
def simulate_surfaces(air,sky_lw,absorbed,F,sky,substep=substep_seconds):
    # Include both the exposed surface at zero depth and the insulated boundary at the slab
    # bottom.
    nodes=int(round(depth/dz))+1
    # Round upward so no integration substep is longer than the requested duration.
    substeps=int(np.ceil(dt/substep))
    Fo=surface_conductivities*(dt/substeps)/(surface_heat_capacities*dz**2)
    # Includes the radiative/convective boundary term, with a conservative 450 K bound.
    boundary=2*Fo+2*(dt/substeps)*(convection_coefficient+4*sigma*450**3)/(surface_heat_capacities*dz)
    if np.max(boundary)>=1:
        raise ValueError("Use a smaller thermal substep for this material/grid configuration")
    return integrate_temperatures(np.asarray(air),np.asarray(sky_lw),np.ascontiguousarray(absorbed),np.ascontiguousarray(F),sky,surface_emissivities,surface_conductivities,surface_heat_capacities,dt,dz,nodes,substeps,convection_coefficient,int(spinup_days*86400/dt))

# For one complete road timeline, run full-canyon and isolated-surface temperature histories,
# integrate their radiation at each pedestrian point, and convert the fields to MRT. Check the
# 900-second spacing before advancing heat storage. Keep the signed reference differences and
# all quality flags.
def calculate_radiant_temperature(data):
    # Put records in the stated key order; time matching and thermal history require consistent
    # chronological ordering.
    data=data.sort_values("datetime").reset_index(drop=True).copy()
    # Parse timestamps for chronological operations. UTC-aware parsing preserves the physical
    # instant across daylight-saving changes.
    times=pd.to_datetime(data.datetime,utc=True)
    if times.duplicated().any() or not times.diff().iloc[1:].eq(pd.Timedelta(seconds=dt)).all():
        raise ValueError("Thermal input must be a complete, unique 15-minute grid; run mapping_10 first")
    row=data.iloc[0]
    F,sky=get_view_factors(row)
    E=data[[s+"_primary_solar" for s in surface_names]].to_numpy(float)
    Jsw,Gsw,absorbed=shortwave_exchange(E,F)
    air=data.AirTemperature.to_numpy(float)
    rh=data.RelativeHumidity.to_numpy(float)
    valid=np.isfinite(air)&np.isfinite(rh)&(rh>=0)&(rh<=100)&np.isfinite(E).all(axis=1)
    air=np.where(valid,air,np.nan)
    Lsky=sky_longwave(air,rh)
    Ts,Jlw,error,warming=simulate_surfaces(air,Lsky,absorbed,F,sky)
    # Defined reference: same primary sunlight/shadows, but isolated surfaces exchange LW with sky.
    # No mutual SW reflections or mutual LW exchange; first reflections still reach the pedestrian.
    # Disable material-to-material exchange in the defined isolated-surface reference, rather
    # than altering the actual canyon.
    F0=np.zeros((5,5))
    # Each reference surface exchanges LW with a full sky field; this is an artificial open-
    # exchange counterfactual.
    sky0=np.ones(5)
    # Keep first-bounce reflection of primary light in the reference; repeated intersurface SW
    # exchange is removed.
    Jsw0=E*surface_albedos
    # Reference surface heating contains only absorption of primary sunlight; its temperatures
    # are solved independently.
    absorbed0=E*(1-surface_albedos)
    Ts0,Jlw0,error0,warming0=simulate_surfaces(air,Lsky,absorbed0,F0,sky0)
    # Align column names with the names expected by the downstream joins and calculations.
    data=data.rename(columns={"AirTemperature":"AirTemperature_C"})
    data["sky_longwave_radiation"]=Lsky
    data["thermal_input_valid"]=valid
    data["thermal_spinup"]=warming|warming0
    data["thermal_energy_residual_Wm2"]=np.max(np.abs(error),axis=1)
    data["no_trapping_energy_residual_Wm2"]=np.max(np.abs(error0),axis=1)
    for i,s in enumerate(surface_names):
        data[s+"_temperature_C"]=Ts[:,i]
        data[s+"_LW_radiosity"]=Jlw[:,i]
        data[s+"_net_LW"]=Jlw@F[i,:]+sky[i]*Lsky-Jlw[:,i]
        data[s+"_no_trapping_temperature_C"]=Ts0[:,i]
    elevation=data.sun_elevation_deg.to_numpy()
    cross=np.sin(np.radians(data.sun_azimuth_deg-data.bearing_deg)).to_numpy()
    day=elevation>0
    # Use a harmless nonzero angle in the intermediate nighttime division; the daylight mask
    # later forces beam exposure to zero.
    tangent=np.tan(np.radians(np.where(day,elevation,45)))
    temp=elevation*(0.998-elevation**2/50000)
    # Existing rotationally averaged standing-person projected-area factor: convert DNI to body-
    # area-normalized direct irradiance.
    paf=np.where(day,0.308*np.cos(np.radians(temp)),0)
    beam=paf*data.direct_normal_irradiance.to_numpy()
    beam[~day]=0
    data["unobstructed_direct_radiation"]=beam
    for side in ["left","right"]:
        x=row[side+"_pedestrian_x"]
        weights,sky_weight=pedestrian_view_factors(row,x)
        # Evaluate the left-building shadow at pedestrian height, not at the road surface.
        left_shadow=max(row.left_building_heights-pedestrian_height,0)/tangent*abs(cross)
        # Evaluate the right-building shadow at pedestrian height using the same transverse
        # solar angle.
        right_shadow=max(row.right_building_heights-pedestrian_height,0)/tangent*abs(cross)
        # A pedestrian receives beam radiation only above the horizon and outside the shadow of
        # the sun-facing building.
        exposed=day & np.where(cross<0,x>left_shadow,x<row.street_width-right_shadow)
        direct=beam*exposed
        # Multiply DHI by the pedestrian full-sphere sky weight. Do not apply another factor of
        # one half.
        diffuse=sky_weight*data.diffuse_radiation.to_numpy()
        # Sum reflected SW radiosities of all five visible surfaces, weighted for this
        # pedestrian location.
        reflected=Jsw@weights
        # Sum LW from visible material surfaces and the sky; surface temperatures retain their
        # preceding thermal history.
        longwave=Jlw@weights+sky_weight*Lsky
        sw=direct+diffuse+reflected
        lw0=Jlw0@weights+sky_weight*Lsky
        sw0=direct+diffuse+Jsw0@weights
        # Convert SW into an equivalent LW load using human absorptivity/emissivity (0.70/0.97)
        # before computing MRT.
        total=longwave+(0.70/0.97)*sw
        # Construct the same equivalent load for the isolated-surface reference, using its own
        # surface temperatures.
        total0=lw0+(0.70/0.97)*sw0
        data[side+"_pedestrian_exposed"]=exposed.astype(int)
        data[side+"_SVF"]=sky_weight
        data[side+"_direct_radiation"]=direct
        data[side+"_direct_blocked"]=beam-direct
        data[side+"_diffuse_radiation"]=diffuse
        data[side+"_reflected_shortwave_radiation"]=reflected
        data[side+"_shortwave_radiation"]=sw
        data[side+"_longwave_radiation"]=longwave
        data[side+"_no_trapping_shortwave_radiation"]=sw0
        data[side+"_no_trapping_longwave_radiation"]=lw0
        # Invert Stefan-Boltzmann for the equivalent absorbed field, then convert Kelvin to
        # Celsius.
        data[side+"_MRT_C"]=(total/sigma)**0.25-273.15
        # Restore the blocked direct beam while keeping the actual surface-temperature history
        # fixed.
        data[side+"_unshaded_MRT_C"]=((total+(0.70/0.97)*(beam-direct))/sigma)**0.25-273.15
        # Remove the received direct beam while retaining diffuse sky, reflected sunlight and
        # longwave exchange.
        data[side+"_no_direct_MRT_C"]=((total-(0.70/0.97)*direct)/sigma)**0.25-273.15
        # Use the independently evolved isolated-surface reference, not an arbitrary subtraction
        # from actual MRT.
        data[side+"_no_trapping_MRT_C"]=(total0/sigma)**0.25-273.15
        data[side+"_shade_MRT_reduction"]=data[side+"_unshaded_MRT_C"]-data[side+"_MRT_C"]
        data[side+"_trapping_MRT_change"]=data[side+"_MRT_C"]-data[side+"_no_trapping_MRT_C"]
        data[side+"_direct_absorbed_flux"]=0.70*direct
        data[side+"_shade_avoided_absorbed_flux"]=0.70*(beam-direct)
        # Retain the signed absorbed-energy difference in W/m2 using separate human shortwave
        # absorptivity and longwave emissivity.
        data[side+"_trapping_absorbed_flux_change"]=0.70*(sw-sw0)+0.97*(longwave-lw0)
    return data.copy()

# Interpolate only missing values enclosed by valid observations no more than max_gap apart. Use
# elapsed time, not row number, as the interpolation coordinate. Do not extrapolate at endpoints
# or fill long outages. Return the table and a row flag recording any successful fill.
def fill_short_gaps(frame,columns,max_gap="2h"):
    result=frame.copy()
    changed=pd.Series(False,index=frame.index)
    elapsed=pd.Series(frame.index,index=frame.index)
    for c in columns:
        s=frame[c]
        # Locate the nearest preceding valid observation for each candidate gap.
        before=elapsed.where(s.notna()).ffill()
        # Locate the nearest following valid observation; missing endpoints therefore cannot be
        # extrapolated.
        after=elapsed.where(s.notna()).bfill()
        # A gap is fillable only when both bounding observations exist and their total
        # separation is within max_gap.
        allowed=s.isna() & ((after-before)<=pd.Timedelta(max_gap))
        # Calculate time-weighted interpolated candidates, restricted to gaps inside the
        # observed time range.
        values=s.interpolate(method="time",limit_area="inside")
        result.loc[allowed,c]=values.loc[allowed]
        changed|=allowed & result[c].notna()
    return result,changed

# Yield a complete UTC timeline for each road, using raw weather/radiation and static road
# geometry. Match observations within 15 minutes and flag short-gap interpolation. Pedestrian
# data is reindexed without inventing counts. Solar position is recomputed for all grid times,
# including missing-counter intervals.
def build_thermal_timeline(data,weather,radiation,times):
    from pvlib.solarposition import get_solarposition
    if not data["datetime"].astype(str).str.contains(r"(?:Z|[+-]\d{2}:\d{2})$",regex=True).all():
        raise ValueError("Old timezone-naive input found. Rerun pedestrian preprocessing and mappings first.")
    data=data.copy()
    # Parse timestamps for chronological operations. UTC-aware parsing preserves the physical
    # instant across daylight-saving changes.
    data["datetime"]=pd.to_datetime(data["datetime"],utc=True)
    weather=weather.copy()
    # Parse timestamps for chronological operations. UTC-aware parsing preserves the physical
    # instant across daylight-saving changes.
    weather["datetime"]=pd.to_datetime(weather["Time"],utc=True)
    radiation=radiation.copy()
    # Parse timestamps for chronological operations. UTC-aware parsing preserves the physical
    # instant across daylight-saving changes.
    radiation["datetime"]=pd.to_datetime(radiation["datetime"],utc=True)
    rad_columns=["shortwave_radiation","direct_radiation","diffuse_radiation","direct_normal_irradiance"]
    weather_columns=["AverageWindDirection","AverageWindSpeed","AirTemperature","RelativeHumidity","AtmosphericPressure"]
    grid=pd.DataFrame({"datetime":times})
    # Keep one record for the specified identity keys; other columns come from the first
    # retained row.
    radiation=radiation.sort_values("datetime").drop_duplicates("datetime")
    # Attach the nearest reading within the stated tolerance on a sorted time axis; keep
    # unmatched timestamps as missing.
    rad=pd.merge_asof(grid,radiation[["datetime"]+rad_columns],on="datetime",direction="nearest",tolerance=pd.Timedelta(minutes=15)).set_index("datetime")
    rad,rad_filled=fill_short_gaps(rad,rad_columns)
    cache={}
    for sensor in data.microclimate.unique():
        # Keep one record for the specified identity keys; other columns come from the first
        # retained row.
        readings=weather[weather.Device_id==sensor].sort_values("datetime").drop_duplicates("datetime")
        # Attach the nearest reading within the stated tolerance on a sorted time axis; keep
        # unmatched timestamps as missing.
        aligned=pd.merge_asof(grid,readings[["datetime"]+weather_columns],on="datetime",direction="nearest",tolerance=pd.Timedelta(minutes=15)).set_index("datetime")
        aligned,filled=fill_short_gaps(aligned,["AverageWindSpeed","AirTemperature","RelativeHumidity"])
        aligned["weather_interpolated"]=filled
        cache[sensor]=aligned
    # Only these geometry/location fields are constant within a road. Weather and pedestrian
    # values must not be copied as if they were static.
    static=["latitude","longitude","microclimate","bearing_deg","opposite_bearing_deg","street_width","footpath_width","left_building_heights","right_building_heights","left_pedestrian_x","right_pedestrian_x","road_width","mean_building_height","canyon_aspect_ratio"]
    static+=[c for c in data if c.startswith("F_")]
    # Process each road independently so geometry, position and thermal history are not mixed
    # between segments.
    for road_id,road in data.groupby("road_segment_id"):
        if road.datetime.duplicated().any():
            raise ValueError("Duplicate road/timestamp records")
        # Reject conflicting supposedly static road values instead of silently using an
        # arbitrary first geometry.
        if (road[static].nunique(dropna=False)>1).any():
            raise ValueError("Road geometry or weather-sensor assignment changes within a segment")
        row=road.iloc[0]
        result=grid.copy()
        result["road_segment_id"]=road_id
        for c in static:
            result[c]=row[c]
        ped=road.set_index("datetime")["pedestrian_average"]
        # Reindex measured counter averages onto the full timeline; new thermal rows keep
        # missing pedestrian counts.
        result["pedestrian_average"]=ped.reindex(times).to_numpy()
        result["pedestrian_observed"]=result.pedestrian_average.notna()
        for c in weather_columns+["weather_interpolated"]:
            result[c]=cache[row.microclimate][c].to_numpy()
        for c in rad_columns:
            result[c]=rad[c].to_numpy()
        result["radiation_interpolated"]=rad_filled.to_numpy()
        # Recompute elevation and azimuth for every physical grid time at this road coordinate,
        # including times with no pedestrian observation.
        position=get_solarposition(times,latitude=row.latitude,longitude=row.longitude)
        result["sun_elevation_deg"]=position.elevation.to_numpy()
        result["sun_azimuth_deg"]=position.azimuth.to_numpy()
        result["is_daylight"]=(result.sun_elevation_deg>0).astype(int)
        # Set all nighttime solar forcing to zero; cooling can continue from longwave,
        # convection and conduction.
        result.loc[result.is_daylight==0,rad_columns]=0
        result.loc[result.is_daylight==0,"radiation_interpolated"]=False
        yield result

# Stream a CSV while keeping each road together even if its records cross a read chunk. Hold
# back the final road of a chunk until the next chunk arrives. Reject road IDs that reappear
# after being yielded, because the thermal model requires one continuous history per road.
def read_roads(path,chunksize=40000):
    # Hold the last road of the current chunk; its remaining records may be in the next chunk.
    pending=None
    # Remember road IDs already emitted so noncontiguous repeated histories can be rejected.
    completed=set()
    for chunk in pd.read_csv(path,chunksize=chunksize):
        # Prepend unfinished records from the previous chunk before separating complete roads.
        block=pd.concat([pending,chunk],ignore_index=True) if pending is not None else chunk
        last=block.road_segment_id.iloc[-1]
        finished=block[block.road_segment_id!=last]
        # Process each road independently so geometry, position and thermal history are not
        # mixed between segments.
        for road_id,road in finished.groupby("road_segment_id",sort=False):
            if road_id in completed:
                raise ValueError("Input CSV must be grouped by road_segment_id")
            completed.add(road_id)
            yield road.reset_index(drop=True)
        # Hold the last road of the current chunk; its remaining records may be in the next
        # chunk.
        pending=block[block.road_segment_id==last].copy()
    if pending is not None and len(pending):
        if pending.road_segment_id.iloc[0] in completed:
            raise ValueError("Noncontiguous road records")
        yield pending.reset_index(drop=True)

# Calculate the ground-shadow interval, sunlight on each ground strip and wall, and primary
# solar forcing before solving repeated reflections. Nighttime forcing is explicitly zero, but
# nighttime rows are retained for the later cooling simulation.
def calculate_shortwave(data):
    data=data.copy()
    data["is_daylight"]=(data["sun_elevation_deg"]>0).astype(int)
    no_sun=data["sun_elevation_deg"]<=0

    # Zero all solar forcing at night, including missing or nearest daytime readings.
    solar_columns=[
        "shortwave_radiation", "direct_radiation",
        "diffuse_radiation", "direct_normal_irradiance"]
    data.loc[no_sun,solar_columns]=0

    data["street_shade_fraction"]=1.0

    # Night/horizon rows do not need a shadow length; avoid division by tan(0).
    shadow_elevation=data["sun_elevation_deg"].where(data["is_daylight"]==1,45)

    # Project the left wall height onto the ground using cotangent of elevation, then take the
    # component across the street.
    L = (data["left_building_heights"]/ np.tan(np.radians(shadow_elevation))
        * abs(np.sin(np.radians(data["sun_azimuth_deg"] - data["bearing_deg"]))))
    # Apply the same shadow-length projection to the right wall; all lengths are in metres.
    R = (
        data["right_building_heights"]/ np.tan(np.radians(shadow_elevation))
        * abs(np.sin(np.radians(data["sun_azimuth_deg"] - data["bearing_deg"]))))
    # The sine of solar azimuth minus forward road bearing identifies the side from which
    # sunlight enters.
    sun_side=np.sin(np.radians(
        data["sun_azimuth_deg"] - data["bearing_deg"]))
    data["sun_side"]=sun_side

    width=data["street_width"]
    left_x=data["left_pedestrian_x"]
    right_x=data["right_pedestrian_x"]

    data["shadow_start_x"] = np.where(sun_side < 0,0,np.maximum(0, width-R))
    data["shadow_end_x"] = np.where(sun_side < 0,np.minimum(L, width),width)

    data.loc[no_sun,"shadow_start_x"]=0
    data.loc[no_sun,"shadow_end_x"]=data.loc[no_sun,"street_width"]

    # Intersect a ground strip with the shadow interval and divide the overlap by the strip
    # width. Return the unshaded fraction of that strip; the three strips are left footpath,
    # asphalt road and right footpath.
    def sunlit_fraction(surface_start, surface_end):
        # The intersection length is max(0, minimum of ends minus maximum of starts).
        shadow_overlap=np.maximum(0,np.minimum(surface_end,data["shadow_end_x"])- np.maximum(surface_start,data["shadow_start_x"]))
        surface_width=surface_end-surface_start

        return 1-(shadow_overlap/surface_width)

    data["road_sunlit_fraction"] = sunlit_fraction(data["footpath_width"], data["street_width"] - data["footpath_width"])
    data["left_footpath_sunlit_fraction"] = sunlit_fraction(0,data["footpath_width"])
    data["right_footpath_sunlit_fraction"] = sunlit_fraction(data["street_width"] - data["footpath_width"], data["street_width"])

    data["road_direct_radiation"] = (data["direct_radiation"]* data["road_sunlit_fraction"])
    data["left_footpath_direct_radiation"] = (data["direct_radiation"]* data["left_footpath_sunlit_fraction"])
    data["right_footpath_direct_radiation"] = (data["direct_radiation"]* data["right_footpath_sunlit_fraction"])

    data["road_diffuse_radiation"] = (data["diffuse_radiation"]* data["F_road_to_sky"])
    data["left_footpath_diffuse_radiation"] = (data["diffuse_radiation"]* data["F_left_footpath_to_sky"])
    data["right_footpath_diffuse_radiation"] = (data["diffuse_radiation"]* data["F_right_footpath_to_sky"])

    data["road_primary_solar"] = (data["road_direct_radiation"]+ data["road_diffuse_radiation"])
    data["left_footpath_primary_solar"] = (data["left_footpath_direct_radiation"]+ data["left_footpath_diffuse_radiation"])
    data["right_footpath_primary_solar"] = (data["right_footpath_direct_radiation"]+ data["right_footpath_diffuse_radiation"])

    left_exposed=np.where(
        sun_side < 0,
        left_x > L,
        left_x < (width-R))

    right_exposed=np.where(
        sun_side < 0,
        right_x > L,
        right_x < (width-R))

    # These are ground-shadow exposure flags in the shortwave output. MRT later recalculates
    # exposure at the configured pedestrian height.
    data["left_pedestrian_exposed"]=left_exposed.astype(int)
    data["right_pedestrian_exposed"]=right_exposed.astype(int)

    shadow=np.where(sun_side<0,L,R)
    shade=shadow/data["street_width"]
    shade=np.clip(shade,0,1)

    data["street_shade_fraction"]=shade
    data.loc[no_sun,"left_pedestrian_exposed"]=0
    data.loc[no_sun,"right_pedestrian_exposed"]=0
    data.loc[no_sun,"street_shade_fraction"]=1
    data["street_direct_radiation"] = (
        data["direct_radiation"]
        * (1-data["street_shade_fraction"]))

    data["wall_direct_unshaded"] = (
        data["direct_normal_irradiance"]
        * np.cos(np.radians(data["sun_elevation_deg"]))
        * abs(np.sin(np.radians(data["sun_azimuth_deg"] - data["bearing_deg"]))))
    cross_sun=np.abs(np.sin(np.radians(data["sun_azimuth_deg"] - data["bearing_deg"])))
    # Initialize the vertical rise of the beam across the canyon before safe division by the
    # cross-street solar component.
    vertical_change=np.zeros(len(data))
    # Evaluate division only where the denominator is safely nonzero; unlike np.where, this
    # avoids calculating the unsafe branch.
    np.divide(
        data["street_width"] * np.tan(np.radians(data["sun_elevation_deg"])),
        cross_sun, out=vertical_change, where=cross_sun > 1e-10)

    # Estimate the illuminated proportion of the left wall from the opposite wall height and
    # beam rise, bounded to 0..1.
    left_wall_sunlit = np.clip(
        (data["left_building_heights"]- data["right_building_heights"] + vertical_change) 
        / data["left_building_heights"],0,1)

    # Estimate the corresponding illuminated proportion of the right wall with the opposite
    # height ordering.
    right_wall_sunlit = np.clip(
        (data["right_building_heights"]- data["left_building_heights"]+ vertical_change) 
        / data["right_building_heights"],0,1)

    data["left_wall_sunlit_fraction"] = np.where(sun_side > 0,left_wall_sunlit,0)
    data["right_wall_sunlit_fraction"] = np.where(sun_side < 0, right_wall_sunlit,0)

    data.loc[no_sun,["left_wall_sunlit_fraction", "right_wall_sunlit_fraction"]]=0

    data["left_wall_direct_radiation"] = (data["wall_direct_unshaded"]* data["left_wall_sunlit_fraction"])
    data["right_wall_direct_radiation"] = (data["wall_direct_unshaded"]* data["right_wall_sunlit_fraction"])

    data["left_wall_diffuse_radiation"] = (data["diffuse_radiation"]* data["F_left_wall_to_sky"])
    data["right_wall_diffuse_radiation"] = (data["diffuse_radiation"]* data["F_right_wall_to_sky"])
    data["left_wall_primary_solar"] = (data["left_wall_direct_radiation"]+ data["left_wall_diffuse_radiation"])
    data["right_wall_primary_solar"] = (data["right_wall_direct_radiation"]+ data["right_wall_diffuse_radiation"])

    solar_columns=[
        "left_wall_primary_solar", "left_footpath_primary_solar",
        "road_primary_solar", "right_footpath_primary_solar",
        "right_wall_primary_solar"]
    data.loc[no_sun,solar_columns]=0

    J,G,absorbed=shortwave_exchange(data[[s+"_primary_solar" for s in surface_names]].to_numpy(float),get_view_factors(data.iloc[0])[0])
    for i,s in enumerate(surface_names):
        data[s+"_SW_radiosity"]=J[:,i]
        data[s+"_total_SW"]=G[:,i]
        data[s+"_absorbed_SW"]=absorbed[:,i]
    return data
