
import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs
from pathlib import Path
import json
import gzip
import base64

# Read model data
path=r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\calculation_3_UTCI.csv"

columns=[
    "road_segment_id","datetime","bearing_deg",
    "is_daylight","analysis_valid",
    "left_direct_UTCI_increase","left_shade_UTCI_reduction","left_trapping_UTCI_change",
    "right_direct_UTCI_increase","right_shade_UTCI_reduction","right_trapping_UTCI_change"
]

data=pd.read_csv(path,usecols=columns)

data["is_daylight"]=data["is_daylight"].astype(str).str.lower().isin(["true","1"])
data["analysis_valid"]=data["analysis_valid"].astype(str).str.lower().isin(["true","1"])
data=data[data["is_daylight"] & data["analysis_valid"]].copy()

effect_columns=[
    "left_direct_UTCI_increase","left_shade_UTCI_reduction","left_trapping_UTCI_change",
    "right_direct_UTCI_increase","right_shade_UTCI_reduction","right_trapping_UTCI_change"
]

data=data.dropna(subset=effect_columns+["bearing_deg","datetime"]).copy()

data["local_datetime"]=pd.to_datetime(data["datetime"],utc=True).dt.tz_convert("Australia/Melbourne")
data=data[data["local_datetime"].dt.year==2025].copy()
data["day_number"]=data["local_datetime"].dt.dayofyear
data["quarter"]=data["local_datetime"].dt.hour*4+data["local_datetime"].dt.minute//15
data=data.sort_values(["road_segment_id","local_datetime"])

# Geometric shading is negative cooling
data["left_shade_UTCI_reduction"]=-data["left_shade_UTCI_reduction"].abs()
data["right_shade_UTCI_reduction"]=-data["right_shade_UTCI_reduction"].abs()

if data.empty:
    raise ValueError("No valid daylight UTCI data found.")

# Average each component across roads with the same orientation at the same time.
# Keep left and right footpaths separate, using equal weight for each valid road.
if data.duplicated(["road_segment_id","local_datetime"]).any():
    raise ValueError("Duplicate road timestamps would give some roads extra weight.")

data["direction"]=np.where(
    abs(np.sin(np.radians(data["bearing_deg"])))>=abs(np.cos(np.radians(data["bearing_deg"]))),
    "E-W","N-S"
)

road_counts=data.groupby("direction")["road_segment_id"].nunique()

averages=data.groupby(["direction","day_number","quarter"],as_index=False)[effect_columns].mean()
counts=data.groupby(["direction","day_number","quarter"])["road_segment_id"].nunique().reset_index(name="road_count")

data=averages.merge(counts,on=["direction","day_number","quarter"],how="left")

# Save the unrounded averages and the number of roads contributing to each point.
data.to_csv(
    r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\utci_orientation_averages.csv",
    index=False
)

# Compress both orientation averages into a standalone HTML
road_data={}
road_info=[]

for direction,group in data.groupby("direction"):

    road_id="North–south" if direction=="N-S" else "East–west"
    bearing=340 if direction=="N-S" else 70

    days={}

    for day,records in group.groupby("day_number"):
        values=records[["quarter"]+effect_columns].round(3).to_numpy().tolist()
        days[str(int(day))]=[[int(row[0])]+row[1:] for row in values]

    road={
        "bearing":bearing,
        "direction":direction,
        "road_count":int(road_counts[direction]),
        "days":days
    }

    compressed=gzip.compress(
        json.dumps(road,separators=(",",":"),allow_nan=False).encode("utf-8"),
        compresslevel=6
    )

    road_data[str(road_id)]=base64.b64encode(compressed).decode("ascii")
    road_info.append({
        "id":road_id,
        "bearing":bearing,
        "direction":direction
    })

print("\nAvailable orientations:")
for road in road_info:
    print(road["id"],"-",road["direction"],"("+str(round(road["bearing"]))+"°)")

print("\nRoads per orientation:",road_counts.to_dict())

# Generate interactive HTML
html=r"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>IRIS Radiative Regimes</title>

<style>
body{
    font-family:Arial,sans-serif;
    margin:20px;
    background:#fafafa;
    color:#222;
}

h2{
    margin-bottom:8px;
}

.controls{
    padding:17px;
    background:white;
    border:1px solid #ddd;
    border-radius:8px;
    display:flex;
    flex-wrap:wrap;
    gap:18px;
    align-items:center;
}

.control{
    display:flex;
    flex-direction:column;
    gap:6px;
}

select,input[type=number]{
    padding:7px;
    border:1px solid #bbb;
    border-radius:5px;
    font-size:14px;
}

#dayPicker{
    width:280px;
    max-width:75vw;
}

#status{
    margin:12px 0;
    color:#a33;
}

#graph3d,#graph2d{
    width:100%;
}

.note{
    color:#555;
    font-size:13px;
    line-height:1.5;
}
</style>
</head>

<body>

<h2>Melbourne pedestrian radiative UTCI effects</h2>
<p id="graphDescription"></p>

<div class="controls">

    <div class="control">
        <label for="roadSelect">Road orientation</label>
        <select id="roadSelect"></select>
    </div>

    <div class="control">
        <label for="modeSelect">Graph type</label>
        <select id="modeSelect">
            <option value="b">Both</option>
            <option value="2">2D</option>
            <option value="3">3D</option>
        </select>
    </div>

    <div class="control">
        <label for="dayPicker">Day of year</label>
        <input id="dayPicker" type="range" min="1" max="365" value="183">
        <span id="selectedDay"></span>
    </div>

    <div class="control" id="scaleControl">
        <label for="yLimit">3D UTCI Impact Y-axis limit (± °C)</label>
        <input id="yLimit" type="number" min="0.1" step="0.5" value="10">
    </div>

</div>

<div id="status"></div>

<p class="note">
The 3D graphs show Melbourne local time on the X-axis,
UTCI Impact (°C) on the Y-axis, and day of year on the Z-axis.
Day 1 corresponds to January 1, 2025. The initial camera orientation
displays the Y-axis vertically.

Geometric shading is plotted below zero as cooling.
Radiative trapping retains its actual sign.

Click the graph legends to enable or disable components
on both footpaths. The stacked counterfactual effects are for
visualization only; they are not an additive decomposition of total UTCI.
</p>

<div id="graph3d"></div>
<div id="graph2d"></div>

<script>
__PLOTLY_JS__
</script>

<script>
const encodedRoads=__ROAD_DATA__;
const roadInfo=__ROAD_INFO__;

const colors=[
    "#2878B5",
    "#E69F00",
    "#CC4678"
];

const names=[
    "Direct solar heating",
    "Geometric shading (cooling)",
    "Radiative trapping"
];

const roadSelect=document.getElementById("roadSelect");
const modeSelect=document.getElementById("modeSelect");
const dayPicker=document.getElementById("dayPicker");
const yLimit=document.getElementById("yLimit");
const graph3d=document.getElementById("graph3d");
const graph2d=document.getElementById("graph2d");

const roadCache={};

let currentRoad=null;
let currentRoadID=null;
let raw3D=null;

let enabled3D=[true,true,true];
let plot3DReady=false;
let plot2DReady=false;
let loading=false;
let loadToken=0;

// Font sizes
const tickLabelSize3D=12.5;
const tickLabelSize2D=15;
const axisTitleSize=16;

// Populate the road dropdown
for(const road of roadInfo){

    const option=document.createElement("option");

    option.value=road.id;

    option.textContent=road.id;

    roadSelect.appendChild(option);
}

// Default orientation
roadSelect.value="North–south";

// Decompress the selected road's data
async function loadRoad(id){

    if(roadCache[id]){
        return roadCache[id];
    }

    if(!("DecompressionStream" in window)){
        throw new Error(
            "This dashboard requires a recent Chrome or Edge browser."
        );
    }

    const binary=Uint8Array.from(
        atob(encodedRoads[id]),
        c=>c.charCodeAt(0)
    );

    const stream=new Blob([binary])
        .stream()
        .pipeThrough(new DecompressionStream("gzip"));

    const content=await new Response(stream).text();

    roadCache[id]=JSON.parse(content);

    return roadCache[id];
}

// Retrieve observations for one day
function getDay(day){
    return currentRoad.days[String(day)]||[];
}

// Calculate symmetric UTCI limits for one day
function dayMaximum(rows){

    let maximum=0;

    for(const row of rows){

        for(let side=0;side<2;side++){

            let positive=0;
            let negative=0;

            for(let k=0;k<3;k++){

                const value=row[1+side*3+k];

                positive+=Math.max(0,value);
                negative+=Math.min(0,value);
            }

            maximum=Math.max(
                maximum,
                positive,
                Math.abs(negative)
            );
        }
    }

    return Math.max(1,maximum);
}

// Calculate default 3D UTCI scale
function roadMaximum(){

    let maximum=1;

    for(const rows of Object.values(currentRoad.days)){
        maximum=Math.max(maximum,dayMaximum(rows));
    }

    return Math.ceil(maximum*2)/2;
}

// Construct 3D arrays for the full year
function makeRaw3D(){

    const result={
        left:Array.from(
            {length:3},
            ()=>Array.from({length:365},()=>Array(96).fill(null))
        ),

        right:Array.from(
            {length:3},
            ()=>Array.from({length:365},()=>Array(96).fill(null))
        )
    };

    for(const [day,rows] of Object.entries(currentRoad.days)){

        const d=Number(day)-1;

        for(const row of rows){

            const q=row[0];

            if(d<0 || d>=365 || q<0 || q>=96){
                continue;
            }

            for(let k=0;k<3;k++){

                result.left[k][d][q]=row[1+k];
                result.right[k][d][q]=row[4+k];
            }
        }
    }

    return result;
}

// Stack positive and negative effects independently
function stack3D(raw){

    const layers=Array.from(
        {length:6},
        ()=>Array.from({length:365},()=>Array(96).fill(null))
    );

    for(let d=0;d<365;d++){

        for(let q=0;q<96;q++){

            let positive=0;
            let negative=0;

            for(let k=0;k<3;k++){

                const value=raw[k][d][q];

                if(value===null || !enabled3D[k]){
                    continue;
                }

                if(value>=0){

                    positive+=value;
                    layers[k*2][d][q]=positive;

                }else{

                    negative+=value;
                    layers[k*2+1][d][q]=negative;
                }
            }
        }
    }

    return layers;
}

// Selected day guide lines:
// X = Melbourne time
// Y = UTCI Impact
// Z = Day of year
function selectedLines(rows,side){

    const offset=side==="left"?1:4;

    const x=[];
    const days=[];
    const top=[];
    const bottom=[];

    const day=Number(dayPicker.value);

    for(const row of rows){

        let positive=0;
        let negative=0;

        for(let k=0;k<3;k++){

            if(!enabled3D[k]){
                continue;
            }

            const value=row[offset+k];

            positive+=Math.max(0,value);
            negative+=Math.min(0,value);
        }

        x.push(row[0]/4);
        days.push(day);

        top.push(positive>0?positive+0.08:null);
        bottom.push(negative<0?negative-0.08:null);
    }

    return [
        {x:x,y:top,z:days},
        {x:x,y:bottom,z:days}
    ];
}

// Build 3D graph traces
function make3DTraces(){

    const traces=[];
    const rows=getDay(Number(dayPicker.value));

    for(const side of ["left","right"]){

        const layers=stack3D(raw3D[side]);

        for(let k=0;k<3;k++){

            for(let sign=0;sign<2;sign++){

                traces.push({

                    type:"surface",

                    x:Array.from(
                        {length:96},
                        (_,i)=>i/4
                    ),

                    y:layers[k*2+sign],

                    z:Array.from(
                        {length:365},
                        (_,d)=>Array(96).fill(d+1)
                    ),

                    customdata:raw3D[side][k],

                    surfacecolor:Array.from(
                        {length:365},
                        ()=>Array(96).fill(0)
                    ),

                    colorscale:[
                        [0,colors[k]],
                        [1,colors[k]]
                    ],

                    cmin:0,
                    cmax:1,
                    showscale:false,
                    opacity:0.80,

                    name:names[k],
                    showlegend:false,

                    hovertemplate:
                        "Melbourne local time: %{x:.2f} h<br>"+
                        "UTCI Impact: %{customdata:.2f}°C<br>"+
                        "Day of year: %{z:.0f}"+
                        "<extra>"+names[k]+"</extra>"
                });
            }
        }

        const lines=selectedLines(rows,side);

        for(const line of lines){

            traces.push({

                type:"scatter3d",

                x:line.x,
                y:line.y,
                z:line.z,

                mode:"lines",

                line:{
                    color:"black",
                    width:6
                },

                showlegend:false,
                hoverinfo:"skip"
            });
        }
    }

    // Clickable 3D legend entries
    for(let k=0;k<3;k++){

        traces.push({

            type:"scatter3d",

            x:[-100],
            y:[-100],
            z:[-100],

            mode:"markers",

            marker:{
                color:colors[k],
                size:9
            },

            name:names[k],

            meta:{
                role:"componentLegend",
                component:k
            },

            showlegend:true,
            visible:enabled3D[k]?true:"legendonly",
            hoverinfo:"skip"
        });
    }

    return traces;
}

// Configure 3D axes
function layout3D(){

    const limit=Number(yLimit.value);

    const scene={

        // X-axis: Melbourne local time
        xaxis:{
            title:{
                text:"Melbourne local time (hours)",
                font:{size:axisTitleSize,color:"#222222"}
            },

            range:[0,24],
            tickvals:[0,4,8,12,16,20,24],
            autorange:false,
            showticklabels:true,

            tickfont:{size:tickLabelSize3D},

            showbackground:true,
            backgroundcolor:"#f7f7f7",
            gridcolor:"#dddddd"
        },

        // Y-axis: UTCI Impact, vertical in initial view
        yaxis:{
            title:{
                text:"UTCI Impact (°C)",
                font:{size:axisTitleSize,color:"#222222"}
            },

            range:[-limit,limit],
            autorange:false,
            showticklabels:true,

            tickfont:{size:tickLabelSize3D},

            showbackground:true,
            backgroundcolor:"#f7f7f7",
            gridcolor:"#dddddd",

            zeroline:true,
            zerolinecolor:"#555555",
            zerolinewidth:2
        },

        // Z-axis: day of year
        zaxis:{
            title:{
                text:"Day of year (2025)",
                font:{size:axisTitleSize,color:"#222222"}
            },

            range:[1,365],
            tickvals:[1,60,120,180,240,300,365],
            autorange:false,
            showticklabels:true,

            tickfont:{size:tickLabelSize3D},

            showbackground:true,
            backgroundcolor:"#f7f7f7",
            gridcolor:"#dddddd"
        },

        // Make Y appear vertical on screen
        camera:{
            up:{
                x:0,
                y:1,
                z:0
            },

            eye:{
                x:1.6,
                y:0.8,
                z:1.4
            },

            center:{
                x:0,
                y:0,
                z:0
            },

            projection:{
                type:"orthographic"
            }
        },

        aspectmode:"manual",

        aspectratio:{
            x:1.4,
            y:1.2,
            z:1.2
        }
    };

    return {

        title:{
            text:"3D radiative UTCI effects — "+currentRoadID,
            x:0.5
        },

        height:850,

        margin:{
            l:30,
            r:30,
            t:115,
            b:125
        },

        legend:{
            orientation:"h",
            x:0.5,
            xanchor:"center",
            y:-0.08,
            yanchor:"top"
        },

        scene:{
            ...scene,

            domain:{
                x:[0,0.49],
                y:[0,1]
            }
        },

        scene2:{
            ...scene,

            camera:JSON.parse(
                JSON.stringify(scene.camera)
            ),

            domain:{
                x:[0.51,1],
                y:[0,1]
            }
        },

        annotations:[
            {
                text:"Left footpath",
                xref:"paper",
                yref:"paper",
                x:0.24,
                y:1.04,
                showarrow:false
            },

            {
                text:"Right footpath",
                xref:"paper",
                yref:"paper",
                x:0.76,
                y:1.04,
                showarrow:false
            }
        ],

        uirevision:"road-"+currentRoadID
    };
}

// Assign separate scenes to left and right footpaths
function assign3DScenes(traces){

    for(let i=0;i<8;i++){
        traces[i].scene="scene";
    }

    for(let i=8;i<16;i++){
        traces[i].scene="scene2";
    }

    for(let i=16;i<traces.length;i++){
        traces[i].scene="scene";
    }

    return traces;
}

// Draw or update 3D graphs
async function draw3D(){

    const traces=assign3DScenes(make3DTraces());
    const layout=layout3D();

    if(!plot3DReady){

        await Plotly.newPlot(
            graph3d,
            traces,
            layout,
            {responsive:true}
        );

        plot3DReady=true;

        graph3d.on("plotly_legendclick",event=>{

            const trace=graph3d.data[event.curveNumber];
            const meta=trace?trace.meta:null;

            if(meta && meta.role==="componentLegend"){

                enabled3D[meta.component]=!enabled3D[meta.component];

                Promise.resolve().then(()=>draw3D());
            }

            return false;
        });

        graph3d.on("plotly_legenddoubleclick",()=>false);

    }else{

        await Plotly.react(
            graph3d,
            traces,
            layout,
            {responsive:true}
        );
    }
}

// Build signed 2D stacked-area graphs
function make2DTraces(rows){

    const traces=[];
    const x=rows.map(row=>row[0]/4);

    for(let side=0;side<2;side++){

        for(let k=0;k<3;k++){

            const values=rows.map(
                row=>row[1+side*3+k]
            );

            for(let sign=0;sign<2;sign++){

                const y=values.map(
                    v=>sign===0?Math.max(0,v):Math.min(0,v)
                );

                traces.push({

                    type:"scatter",

                    x:x,
                    y:y,

                    xaxis:side===0?"x":"x2",
                    yaxis:side===0?"y":"y2",

                    mode:"lines",

                    stackgroup:
                        (side===0?"left":"right")+
                        (sign===0?"positive":"negative"),

                    legendgroup:String(k),

                    name:names[k],

                    showlegend:side===0 && sign===0,

                    line:{
                        color:colors[k],
                        width:1.5
                    },

                    hovertemplate:
                        "Melbourne local time: %{x:.2f} h<br>"+
                        "UTCI Impact: %{y:.2f}°C"+
                        "<extra>"+names[k]+"</extra>"
                });
            }
        }
    }

    return traces;
}

// Configure 2D axes
function layout2D(rows){

    const maximum=dayMaximum(rows)*1.12;

    return {

        title:{
            text:"2D radiative UTCI effects — "+currentRoadID+", Day "+dayPicker.value,
            x:0.5,
            y:0.985
        },

        height:810,

        margin:{
            l:85,
            r:35,
            t:110,
            b:145
        },

        hovermode:"x unified",

        legend:{
            orientation:"h",
            x:0.5,
            xanchor:"center",
            y:-0.18,
            yanchor:"top",
            groupclick:"togglegroup"
        },

        xaxis:{
            title:{
                text:"Melbourne local time (hours)",
                font:{size:axisTitleSize}
            },

            range:[5,21],
            dtick:2,
            autorange:false,

            tickfont:{size:tickLabelSize2D},

            anchor:"y",
            domain:[0,1]
        },

        yaxis:{
            title:{
                text:"UTCI Impact (°C)",
                font:{size:axisTitleSize}
            },

            range:[-maximum,maximum],
            autorange:false,

            tickfont:{size:tickLabelSize2D},

            zeroline:true,
            zerolinecolor:"#555555",

            domain:[0.57,0.91]
        },

        xaxis2:{
            title:{
                text:"Melbourne local time (hours)",
                font:{size:axisTitleSize}
            },

            range:[5,21],
            dtick:2,
            autorange:false,

            tickfont:{size:tickLabelSize2D},

            anchor:"y2",
            domain:[0,1]
        },

        yaxis2:{
            title:{
                text:"UTCI Impact (°C)",
                font:{size:axisTitleSize}
            },

            range:[-maximum,maximum],
            autorange:false,

            tickfont:{size:tickLabelSize2D},

            zeroline:true,
            zerolinecolor:"#555555",

            domain:[0.11,0.45]
        },

        annotations:[
            {
                text:"Left footpath",
                xref:"paper",
                yref:"paper",
                x:0.5,
                y:0.95,
                showarrow:false
            },

            {
                text:"Right footpath",
                xref:"paper",
                yref:"paper",
                x:0.5,
                y:0.49,
                showarrow:false
            }
        ]
    };
}

// Draw or update 2D graphs
async function draw2D(){

    const rows=getDay(Number(dayPicker.value));
    const traces=make2DTraces(rows);

    if(!plot2DReady){

        await Plotly.newPlot(
            graph2d,
            traces,
            layout2D(rows),
            {responsive:true}
        );

        plot2DReady=true;

    }else{

        await Plotly.react(
            graph2d,
            traces,
            layout2D(rows),
            {responsive:true}
        );
    }
}

// Update selected day
function updateDay(){

    if(loading || !currentRoad){
        return;
    }

    const day=Number(dayPicker.value);

    const date=new Date(
        Date.UTC(2025,0,day)
    ).toISOString().slice(0,10);

    document.getElementById("selectedDay").textContent=
        "Day "+day+" ("+date+")";

    const rows=getDay(day);

    document.getElementById("status").textContent=
        rows.length?"":"No valid daylight observations for this day";

    // Update 2D data and limits
    if(plot2DReady){

        const traces=make2DTraces(rows);
        const indices=traces.map((_,i)=>i);

        Plotly.restyle(graph2d,{
            x:traces.map(trace=>trace.x),
            y:traces.map(trace=>trace.y)
        },indices);

        const maximum=dayMaximum(rows)*1.12;

        Plotly.relayout(graph2d,{

            "title.text":
                "2D radiative UTCI effects — "+
                currentRoadID+", Day "+day,

            "yaxis.range":[-maximum,maximum],
            "yaxis2.range":[-maximum,maximum],

            "yaxis.autorange":false,
            "yaxis2.autorange":false
        });
    }

    // Update selected-day guides in 3D
    if(plot3DReady){

        const left=selectedLines(rows,"left");
        const right=selectedLines(rows,"right");
        const lines=[...left,...right];

        Plotly.restyle(graph3d,{
            x:lines.map(line=>line.x),
            y:lines.map(line=>line.y),
            z:lines.map(line=>line.z)
        },[6,7,14,15]);
    }
}

// Switch road without rerunning Python
async function selectRoad(){

    const token=++loadToken;
    loading=true;

    document.getElementById("status").textContent=
        "Loading orientation...";

    try{

        const id=roadSelect.value;
        const road=await loadRoad(id);

        if(token!==loadToken){
            return;
        }

        currentRoadID=id;
        currentRoad=road;

        raw3D=makeRaw3D();
        enabled3D=[true,true,true];

        yLimit.value=roadMaximum();

        const bearing=Math.round(road.bearing);
        const opposite=(bearing+180)%360;

        const forwardText=
            String(bearing).padStart(3,"0")+"°";

        const oppositeText=
            String(opposite).padStart(3,"0")+"°";

        const directionText=
            road.direction==="E-W"
            ?"roughly east–west"
            :"roughly north–south";

        document.getElementById("graphDescription").textContent=
            "Below are 3-dimensional stacked surface graphs. "+
            "They show Melbourne local time on the X-axis, "+
            "UTCI Impact (°C) on the Y-axis, and day of year "+
            "on the Z-axis. The Y-axis is vertically oriented "+
            "in the initial view. Day 1 signifies January 1st, 2025. "+
            "The graphs represent road segments facing bearings of "+
            forwardText+"–"+oppositeText+
            " ("+directionText+"). "+
            "These are equal-weight averages across "+road.road_count+
            " "+id.toLowerCase()+" roads, calculated separately for each footpath. "+
            "Each point uses the available valid daylight road records at that date and time.";

        await draw3D();
        await draw2D();

        loading=false;

        updateDay();
        updateMode();

    }catch(error){

        loading=false;

        document.getElementById("status").textContent=
            "Error: "+error.message;

        console.error(error);
    }
}

// Select 2D, 3D or both
function updateMode(){

    const mode=modeSelect.value;

    graph3d.style.display=
        mode==="2"?"none":"block";

    graph2d.style.display=
        mode==="3"?"none":"block";

    document.getElementById("scaleControl").style.display=
        mode==="2"?"none":"flex";

    if(plot3DReady && mode!=="2"){
        Plotly.Plots.resize(graph3d);
    }

    if(plot2DReady && mode!=="3"){
        Plotly.Plots.resize(graph2d);
    }
}

// Change the symmetric 3D UTCI Y-axis scale
function updateScale(){

    if(!plot3DReady){
        return;
    }

    const maximum=Number(yLimit.value);

    if(!Number.isFinite(maximum) || maximum<=0){

        document.getElementById("status").textContent=
            "Enter a positive UTCI Impact axis limit.";

        return;
    }

    Plotly.relayout(graph3d,{

        "scene.yaxis.range":[-maximum,maximum],
        "scene2.yaxis.range":[-maximum,maximum],

        "scene.yaxis.autorange":false,
        "scene2.yaxis.autorange":false
    });

    document.getElementById("status").textContent="";
}

// Event handlers
roadSelect.addEventListener("change",selectRoad);
modeSelect.addEventListener("change",updateMode);
dayPicker.addEventListener("input",updateDay);
yLimit.addEventListener("change",updateScale);

// Initialize
updateMode();
selectRoad();

</script>
</body>
</html>
"""

html=html.replace("__PLOTLY_JS__",get_plotlyjs())
html=html.replace("__ROAD_DATA__",json.dumps(road_data))
html=html.replace("__ROAD_INFO__",json.dumps(road_info))

# Save HTML without opening the browser
output=Path(
    r"C:\Users\prith\Desktop\School\Other Suff\IRIS\data\processed\utci_effect_dashboard.html"
)

output.write_text(html,encoding="utf-8")

print("\nDashboard generated successfully.")
print("File:",output)
print("Size:",round(output.stat().st_size/1024/1024,2),"MB")
print("Orientations included:",len(road_info))
