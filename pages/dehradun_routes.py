import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import streamlit as st
from streamlit_folium import folium_static
from src.utils.dehradun_router import DehradunRouter
import pandas as pd

st.set_page_config(
    page_title="Dehradun Route Finder",
    page_icon="🗺️",
    layout="wide"
)

st.title("🗺️ Dehradun Route Finder")
st.markdown("""
This tool helps you find the shortest route between popular locations in Dehradun.
Select your start and destination points, and we'll show you the optimal route!
""")

# Initialize the router
router = DehradunRouter()

if router.graph is None:
    st.error("Failed to load Dehradun road network. Please try again later.")
    st.stop()

# Create two columns for the interface
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("Route Selection")
    
    # Get location names
    location_names = router.get_location_names()
    
    # Location selection
    start_location = st.selectbox(
        "Select start location:",
        location_names,
        help="Choose your starting point"
    )
    
    end_location = st.selectbox(
        "Select destination:",
        location_names,
        index=1,
        help="Choose your destination"
    )
    
    if start_location == end_location:
        st.warning("Start and destination must be different.")
        st.stop()
    
    # Find route button
    if st.button("Find Shortest Route", type="primary"):
        with st.spinner("Calculating route..."):
            # Get coordinates
            start_coords = router.locations[start_location]
            end_coords = router.locations[end_location]
            
            # Find nearest nodes
            origin_node = router.get_nearest_node(start_coords[0], start_coords[1])
            destination_node = router.get_nearest_node(end_coords[0], end_coords[1])
            
            # Calculate route
            route = router.get_shortest_route(origin_node, destination_node)
            
            if route is None:
                st.error("No route found.")
                st.stop()
            
            # Get route information
            route_info = router.get_route_info(route)
            
            # Create and display the map
            route_map = router.create_route_map(route, start_location, end_location)
            
            # Display route information
            st.subheader("Route Information")
            st.metric("Distance", f"{route_info['distance_km']:.1f} km")
            st.metric("Estimated Time", f"{route_info['estimated_time_min']:.0f} minutes")
            
            # Display road types breakdown
            st.subheader("Road Types")
            road_types_df = pd.DataFrame([
                {"Road Type": k, "Length (km)": v}
                for k, v in route_info['road_types'].items()
            ])
            st.dataframe(road_types_df, use_container_width=True)

with col2:
    if 'route_map' in locals():
        folium_static(route_map, width=800, height=600)
    else:
        # Show initial map with all locations
        initial_map = router.create_route_map([], "", "")
        folium_static(initial_map, width=800, height=600)

# Add footer
st.markdown("---")
st.markdown("""
### About this tool
- Uses real OpenStreetMap data for accurate routing
- Shows the shortest path between popular Dehradun locations
- Provides detailed route information including distance and estimated time
- Displays a breakdown of road types along the route
""") 