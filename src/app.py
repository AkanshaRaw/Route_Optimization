import streamlit as st
import folium
from streamlit_folium import folium_static
import osmnx as ox
from utils.real_time_router import RealTimeRouter
from utils.traffic_api import TrafficAPI
import pandas as pd
import numpy as np
from datetime import datetime
import time
import os
from utils.dehradun_router import DehradunRouter
import networkx as nx
from utils.benchmark import AlgorithmBenchmark
from utils.graph_generator import simple_weighted_graph, negative_weight_graph
from utils.graph_loader import load_graph_from_csv
import matplotlib.pyplot as plt
import importlib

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

mode = st.sidebar.radio(
    "Select Mode",
    ["Map Route Optimizer", "Graph Algorithm Comparator"],
    help="Choose 'Dehradun Mode' for popular locations and optimized Dehradun routing, or use the Graph Algorithm Comparator for benchmarking."
)


if mode == "Map Route Optimizer":
    router = DehradunRouter()
    if router.graph is None:
        st.error("Failed to load Dehradun road network. Please try again later.")
        st.stop()
    st.subheader("Dehradun Route Finder (Popular Locations)")
    location_names = router.get_location_names()
    col1, col2 = st.columns([1, 2])
    with col1:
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
        algorithm = st.selectbox(
            "Route Optimization Algorithm",
            ["a_star", "dijkstra", "bidirectional_dijkstra"],
            help="Select the algorithm for finding the optimal route"
        )
        if st.button("Find Shortest Route", type="primary"):
            with st.spinner("Calculating route..."):
                start_coords = router.locations[start_location]
                end_coords = router.locations[end_location]
                origin_node = router.get_nearest_node(start_coords[0], start_coords[1])
                destination_node = router.get_nearest_node(end_coords[0], end_coords[1])
                route = None
                if algorithm == "a_star":
                    try:
                        route = nx.astar_path(router.graph, origin_node, destination_node, weight='length')
                    except Exception:
                        route = None
                elif algorithm == "dijkstra":
                    route = router.get_shortest_route(origin_node, destination_node)
                elif algorithm == "bidirectional_dijkstra":
                    bidij = importlib.import_module('algorithms.bidirectional_dijkstra').shortest_path
                    path, _ = bidij(router.graph, origin_node, destination_node)
                    route = path
                if route is None:
                    st.error("No route found.")
                    st.stop()
                route_info = router.get_route_info(route)
                route_map = router.create_route_map(route, start_location, end_location)
                st.subheader("Route Information")
                st.metric("Distance", f"{route_info['distance_km']:.1f} km")
                st.metric("Estimated Time", f"{route_info['estimated_time_min']:.0f} minutes")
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
            initial_map = router.create_route_map([], "", "")
            folium_static(initial_map, width=800, height=600)
    st.markdown("---")

elif mode == "Graph Algorithm Comparator":
    st.subheader("Graph Algorithm Comparator & Benchmarking")
    # Graph selection/generation
    graph_type = st.selectbox(
        "Select graph type:",
        ["Simple Weighted Graph", "Negative Weight Graph", "Upload Graph (GraphML)", "Upload Graph (CSV)"]
    )
    G = None
    if graph_type == "Simple Weighted Graph":
        G = simple_weighted_graph()
        st.success("Loaded simple weighted graph.")
    elif graph_type == "Negative Weight Graph":
        G = negative_weight_graph()
        st.success("Loaded negative weight graph.")
    elif graph_type == "Upload Graph (GraphML)":
        uploaded_file = st.file_uploader("Upload a GraphML file", type=["graphml"], key="graphml")
        if uploaded_file is not None:
            import io
            import osmnx as ox
            G = ox.load_graphml(io.BytesIO(uploaded_file.read()))
            st.success("Graph uploaded successfully.")
    elif graph_type == "Upload Graph (CSV)":
        uploaded_file = st.file_uploader("Upload a CSV file (columns: source,target,weight)", type=["csv"], key="csv")
        if uploaded_file is not None:
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
                tmp.write(uploaded_file.read())
                tmp_path = tmp.name
            G = load_graph_from_csv(tmp_path)
            st.success("CSV graph uploaded successfully.")
    if G is not None:
        st.write(f"Number of nodes: {G.number_of_nodes()}, Number of edges: {G.number_of_edges()}")
        # Node selection
        nodes = list(G.nodes())
        start_node = st.selectbox("Select start node:", nodes, key="start_node")
        end_node = st.selectbox("Select end node:", nodes, key="end_node")
        # Visualize the graph
        pos = None
        try:
            pos = nx.spring_layout(G, seed=42)
        except Exception:
            pos = None
        fig, ax = plt.subplots(figsize=(6, 4))
        nx.draw(G, pos=pos, with_labels=True, node_color='lightblue', edge_color='gray', ax=ax)
        ax.set_title("Graph Visualization")
        st.pyplot(fig)
    # Algorithm selection
        available_algorithms = {
            "Dijkstra": (lambda g, s, e: __import__('algorithms.dijkstra', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "A*": (lambda g, s, e: __import__('algorithms.a_star', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "Bellman-Ford": (lambda g, s, e: __import__('algorithms.bellman_ford', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "Floyd-Warshall": (lambda g, s, e: __import__('algorithms.floyd_warshall', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "Johnson": (lambda g, s, e: __import__('algorithms.johnson', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "SPFA": (lambda g, s, e: __import__('algorithms.spfa', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "Bidirectional Dijkstra": (lambda g, s, e: __import__('algorithms.bidirectional_dijkstra', fromlist=['shortest_path']).shortest_path(g, s, e)),
            "Yen's K-Shortest": (lambda g, s, e: __import__('algorithms.yen_k_shortest', fromlist=['shortest_path']).shortest_path(g, s, e, 2)),
        }
        selected_algorithms = st.multiselect(
            "Select algorithms to compare:",
            list(available_algorithms.keys()),
            default=["Dijkstra", "A*"]
        )
        if st.button("Run Benchmark"):
            with st.spinner("Running benchmarks..."):
                algorithms_to_run = {name: available_algorithms[name] for name in selected_algorithms}
                benchmark = AlgorithmBenchmark()
                results_df = benchmark.run_benchmark(algorithms_to_run, G, start_node, end_node)
                st.success("Benchmark complete!")
                st.dataframe(results_df)
                # Visualize the shortest path(s) for each algorithm
                fig, ax = plt.subplots(figsize=(6, 4))
                nx.draw(G, pos=pos, with_labels=True, node_color='lightblue', edge_color='gray', ax=ax)
                colors = ['red', 'green', 'orange', 'purple', 'blue', 'brown', 'pink', 'cyan']
                for i, row in results_df.iterrows():
                    if row.get('success', False) and row.get('path_length', 0) > 1:
                        # Try to get the path from the benchmark result
                        try:
                            path, _ = algorithms_to_run[row['algorithm']](G, start_node, end_node)
                            edges = list(zip(path, path[1:]))
                            nx.draw_networkx_edges(G, pos, edgelist=edges, width=3, edge_color=colors[i % len(colors)], ax=ax, label=row['algorithm'])
                        except Exception:
                            pass
                ax.set_title("Graph with Shortest Paths")
                st.pyplot(fig)
                st.markdown("---")
                st.markdown("**Legend:** Execution time (seconds), Memory used (MB), Path length (number of nodes), Path cost (total weight). Success = algorithm found a path.")
else:
    st.info("Please select a mode from the sidebar.") 