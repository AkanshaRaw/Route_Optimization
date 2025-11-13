import osmnx as ox
import networkx as nx
import folium
from streamlit_folium import folium_static
import streamlit as st
from typing import Dict, Tuple, List, Optional
import pandas as pd

@st.cache_data
def get_dehradun_locations() -> Dict[str, Tuple[float, float]]:
    return {
        "Clock Tower": (30.3253, 78.0413),
        "ISBT": (30.2881, 78.0428),
        "Rajpur Road": (30.3440, 78.0689),
        "Pacific Mall": (30.3387, 78.0554),
        "Forest Research Institute": (30.3417, 77.9996),
        "Robber's Cave": (30.3752, 78.0689),
        "Sahastradhara": (30.3879, 78.1231),
        "Mussoorie Road": (30.4059, 78.0300),
        "Buddha Temple": (30.3358, 78.0433),
        "Paltan Bazaar": (30.3218, 78.0440),
        "Tapkeshwar Temple": (30.3470, 78.0089),
        "Indian Military Academy (IMA)": (30.3344, 77.9620),
        "Lachhiwala Nature Park": (30.1770, 78.1400),
        "Dehradun Zoo (Malsi Deer Park)": (30.3957, 78.0772),
        "Khalanga War Memorial": (30.3807, 78.0833),
        "Mindrolling Monastery": (30.2647, 78.0381),
        "Maldevta": (30.3450, 78.1150),
        "Shikhar Falls": (30.3800, 78.0600),
        "Regional Science Centre Dehradun": (30.2241, 77.9355),
        "Parade Ground": (30.3200, 78.0400),
        "Jhanda Sahib Gurudwara (Jhanda Mela Ground)": (30.3174, 78.0440),
        "Tapovan Temple": (30.3957, 78.0772),
        "Fun Valley Water Park": (30.1347, 78.1065),
        "Rajaji National Park (entry point)": (30.0800, 78.1500),
        "Doon University": (30.2798, 78.0945),
        "Graphic Era Hill University (GEHU)": (30.267469, 77.995927),
    }

@st.cache_data
def load_dehradun_graph() -> Optional[nx.DiGraph]:
    try:
        G = ox.graph_from_place("Dehradun, Uttarakhand, India", network_type="drive")
        return nx.DiGraph(G)
    except Exception as e:
        st.error(f"Error loading map data: {e}")
        return None

class DehradunRouter:
    def __init__(self):
        self.locations = get_dehradun_locations()
        self.graph = load_dehradun_graph()

    def get_shortest_route(self, origin_node: int, destination_node: int) -> Optional[List[int]]:
        try:
            return nx.shortest_path(self.graph, origin_node, destination_node, weight='length')
        except nx.NetworkXNoPath:
            st.error("No path exists between these locations.")
            return None

    def get_route_length_km(self, route: List[int]) -> float:
        length = 0
        for i in range(len(route) - 1):
            edge_data = self.graph.get_edge_data(route[i], route[i+1], 0)
            length += edge_data.get('length', 0)
        return length / 1000

    def create_route_map(self, route: List[int], start_name: str, end_name: str) -> folium.Map:
        route_coords = [(self.graph.nodes[node]['y'], self.graph.nodes[node]['x']) for node in route]
        if route_coords:
            center_lat = sum([pt[0] for pt in route_coords]) / len(route_coords)
            center_lon = sum([pt[1] for pt in route_coords]) / len(route_coords)
        else:
            # Default center: Clock Tower
            center_lat, center_lon = self.locations["Clock Tower"]

        route_map = folium.Map(location=[center_lat, center_lon], zoom_start=13)
        
        if route_coords:
            folium.PolyLine(route_coords, color='blue', weight=6, opacity=0.7).add_to(route_map)
            folium.Marker(route_coords[0], popup=f"Start: {start_name}", 
                         icon=folium.Icon(color='green')).add_to(route_map)
            folium.Marker(route_coords[-1], popup=f"End: {end_name}", 
                         icon=folium.Icon(color='red')).add_to(route_map)

        for name, coords in self.locations.items():
            folium.CircleMarker(
                location=[coords[0], coords[1]],
                radius=5,
                popup=name,
                color='gray',
                fill=True
            ).add_to(route_map)

        return route_map

    def get_route_info(self, route: List[int]) -> Dict:
        distance = self.get_route_length_km(route)
        estimated_time = (distance / 30) * 60  # in minutes
        road_types = {}
        for i in range(len(route) - 1):
            edge_data = self.graph.get_edge_data(route[i], route[i+1], 0)
            road_type = edge_data.get('highway', 'unknown')
            length = edge_data.get('length', 0) / 1000  # convert to km
            road_types[road_type] = road_types.get(road_type, 0) + length
        return {
            'distance_km': distance,
            'estimated_time_min': estimated_time,
            'road_types': road_types
        }

    def get_location_names(self) -> List[str]:
        return list(self.locations.keys())

    def get_nearest_node(self, lat: float, lon: float) -> int:
        return ox.distance.nearest_nodes(self.graph, lon, lat) 