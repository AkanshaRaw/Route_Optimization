import streamlit as st
import folium
from streamlit_folium import folium_static
import osmnx as ox
from src.utils.real_time_router import RealTimeRouter
from src.utils.traffic_api import TrafficAPI
import pandas as pd
import numpy as np
from datetime import datetime
import time
import os

st.set_page_config(
    page_title="Intelligent Route Optimization System",
    page_icon="🗺️",
    layout="wide"
)

st.title("Intelligent Route Optimization System")
st.subheader("Real-Time Traffic-Aware Route Planning")

# Initialize session state
if 'router' not in st.session_state:
    st.session_state.router = None
if 'traffic_updates' not in st.session_state:
    st.session_state.traffic_updates = []
if 'last_update' not in st.session_state:
    st.session_state.last_update = None
if 'selected_points' not in st.session_state:
    st.session_state.selected_points = {'start': None, 'end': None}

# Sidebar controls
st.sidebar.header("Route Settings")

# API Selection
api_type = st.sidebar.selectbox(
    "Traffic Data Provider",
    ["tomtom", "here", "google"],
    help="Select the traffic data provider for real-time updates"
)

api_key = st.sidebar.text_input(
    f"{api_type.upper()} API Key",
    type="password",
    help="Enter your API key for the selected provider"
)

if api_key:
    os.environ[f"{api_type.upper()}_API_KEY"] = api_key

# Place selection
place = st.sidebar.text_input(
    "Enter location (e.g., 'Dehradun, India')",
    help="Enter the city or area you want to analyze"
)

if st.sidebar.button("Load Road Network"):
    with st.spinner("Loading road network and traffic data..."):
        st.session_state.router = RealTimeRouter(place=place, api_type=api_type)
        if st.session_state.router.graph:
            st.success(f"Loaded road network with {st.session_state.router.graph.number_of_nodes()} nodes")
            # Start traffic updates
            st.session_state.router.start_traffic_updates(update_interval=30)
        else:
            st.error("Failed to load road network")

# Main content area
if st.session_state.router and st.session_state.router.graph:
    # Get bounds for the map
    bounds = ox.utils_geo.bbox_from_point(
        (st.session_state.router.graph.nodes[list(st.session_state.router.graph.nodes)[0]]['y'],
         st.session_state.router.graph.nodes[list(st.session_state.router.graph.nodes)[0]]['x']),
        dist=5000
    )
    
    # Create a map centered on the area
    m = folium.Map(
        location=[
            (bounds[0] + bounds[1]) / 2,
            (bounds[2] + bounds[3]) / 2
        ],
        zoom_start=13
    )
    
    # Add the road network to the map
    for u, v, data in st.session_state.router.graph.edges(data=True):
        if 'geometry' in data:
            # Get traffic data for this edge
            traffic_data = st.session_state.router.traffic_data.get((u, v, 0), {})
            congestion = traffic_data.get('congestion_level', 0)
            
            # Color based on congestion
            color = 'green' if congestion < 0.3 else 'yellow' if congestion < 0.7 else 'red'
            
            folium.PolyLine(
                locations=[(coord[1], coord[0]) for coord in data['geometry'].coords],
                color=color,
                weight=2,
                opacity=0.7,
                popup=f"Congestion: {congestion*100:.1f}%"
            ).add_to(m)
    
    # Add click handler for selecting points
    m.add_child(folium.ClickForLatLng(format_str='lat: {lat}, lng: {lng}'))
    
    # Display the map
    folium_static(m, width=1000, height=600)
    
    # Point selection instructions
    st.info("Click on the map to select start and end points for your route")
    
    # Algorithm selection
    algorithm = st.sidebar.selectbox(
        "Route Optimization Algorithm",
        ["a_star", "dijkstra", "k_shortest"],
        help="Select the algorithm for finding the optimal route"
    )
    
    k = 1
    if algorithm == "k_shortest":
        k = st.sidebar.slider(
            "Number of alternative routes",
            1, 5, 3,
            help="Select how many alternative routes to display"
        )
    
    # Get clicked points from the map
    clicked_points = st.session_state.get('clicked_points', [])
    if len(clicked_points) >= 2:
        start_point = clicked_points[0]
        end_point = clicked_points[1]
        
        if st.sidebar.button("Find Optimal Route"):
            with st.spinner("Calculating optimal route..."):
                routes = st.session_state.router.get_optimized_route(
                    start=(start_point['lat'], start_point['lng']),
                    end=(end_point['lat'], end_point['lng']),
                    algorithm=algorithm,
                    k=k
                )
                
                # Create a new map for the route
                route_map = folium.Map(
                    location=[(start_point['lat'] + end_point['lat'])/2,
                             (start_point['lng'] + end_point['lng'])/2],
                    zoom_start=13
                )
                
                # Add start and end markers
                folium.Marker(
                    [start_point['lat'], start_point['lng']],
                    popup="Start",
                    icon=folium.Icon(color='green', icon='info-sign')
                ).add_to(route_map)
                
                folium.Marker(
                    [end_point['lat'], end_point['lng']],
                    popup="End",
                    icon=folium.Icon(color='red', icon='info-sign')
                ).add_to(route_map)
                
                # Add routes to the map
                colors = ['blue', 'purple', 'orange', 'brown', 'pink']
                for i, (path, cost) in enumerate(routes):
                    color = colors[i % len(colors)]
                    
                    # Get traffic info for the route
                    traffic_info = st.session_state.router.get_traffic_info(path)
                    
                    # Add route to the map
                    route_coords = []
                    for j in range(len(path) - 1):
                        u, v = path[j], path[j + 1]
                        if 'geometry' in st.session_state.router.graph[u][v]:
                            route_coords.extend([(coord[1], coord[0]) for coord in st.session_state.router.graph[u][v]['geometry'].coords])
                    
                    folium.PolyLine(
                        route_coords,
                        color=color,
                        weight=5,
                        opacity=0.8,
                        popup=f"Route {i+1}<br>Distance: {traffic_info['total_distance']/1000:.1f} km<br>Time: {traffic_info['estimated_time']/60:.1f} min"
                    ).add_to(route_map)
                
                # Display the route map
                folium_static(route_map, width=1000, height=600)
                
                # Display route information
                st.subheader("Route Information")
                for i, (path, cost) in enumerate(routes):
                    traffic_info = st.session_state.router.get_traffic_info(path)
                    st.write(f"Route {i+1}:")
                    st.write(f"- Distance: {traffic_info['total_distance']/1000:.1f} km")
                    st.write(f"- Estimated Time: {traffic_info['estimated_time']/60:.1f} minutes")
                    st.write(f"- Average Congestion: {traffic_info['average_congestion']*100:.1f}%")
                    
                    # Display segment information
                    st.write("Segment Details:")
                    segments_df = pd.DataFrame(traffic_info['segments'])
                    st.dataframe(segments_df)
                    
                    st.write("---")
else:
    st.info("Please load a road network first by entering a location and clicking 'Load Road Network'.") 