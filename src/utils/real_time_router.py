import osmnx as ox
import networkx as nx
import numpy as np
from typing import Dict, List, Tuple, Optional
import time
from datetime import datetime
import threading
import queue

class RealTimeRouter:
    def __init__(self, place: str = None, bbox: Tuple[float, float, float, float] = None):
        """
        Initialize the real-time router with a road network.
        
        Args:
            place: Name of the place (e.g., "Dehradun, India")
            bbox: Tuple of (north, south, east, west) coordinates
        """
        self.graph = None
        self.traffic_data = {}
        self.update_queue = queue.Queue()
        self.is_running = False
        self.update_thread = None
        
        # Load the road network
        if place:
            self.graph = ox.graph_from_place(place, network_type='drive')
        elif bbox:
            self.graph = ox.graph_from_bbox(bbox[0], bbox[1], bbox[2], bbox[3], network_type='drive')
        
        if self.graph:
            # Simplify the graph
            self.graph = ox.simplify_graph(self.graph)
            # Initialize traffic data
            self._initialize_traffic_data()
    
    def _initialize_traffic_data(self):
        """Initialize traffic data for all edges."""
        for u, v, k in self.graph.edges(keys=True):
            self.traffic_data[(u, v, k)] = {
                'base_speed': self.graph[u][v][k].get('speed', 50),  # Default speed in km/h
                'current_speed': self.graph[u][v][k].get('speed', 50),
                'congestion_level': 0,  # 0-1 scale
                'last_update': time.time()
            }
    
    def start_traffic_updates(self, update_interval: int = 60):
        """
        Start the traffic update thread.
        
        Args:
            update_interval: Time between updates in seconds
        """
        self.is_running = True
        self.update_thread = threading.Thread(
            target=self._traffic_update_loop,
            args=(update_interval,),
            daemon=True
        )
        self.update_thread.start()
    
    def stop_traffic_updates(self):
        """Stop the traffic update thread."""
        self.is_running = False
        if self.update_thread:
            self.update_thread.join()
    
    def _traffic_update_loop(self, update_interval: int):
        """Background thread for updating traffic data."""
        while self.is_running:
            self._update_traffic_data()
            time.sleep(update_interval)
    
    def _update_traffic_data(self):
        """Update traffic data for all edges."""
        # In a real implementation, this would fetch data from a traffic API
        # For now, we'll simulate traffic changes
        for edge in self.traffic_data:
            # Simulate random traffic changes
            congestion = np.random.random()
            self.traffic_data[edge]['congestion_level'] = congestion
            self.traffic_data[edge]['current_speed'] = (
                self.traffic_data[edge]['base_speed'] * (1 - congestion * 0.7)
            )
            self.traffic_data[edge]['last_update'] = time.time()
    
    def get_optimized_route(
        self,
        start: Tuple[float, float],
        end: Tuple[float, float],
        algorithm: str = 'a_star',
        k: int = 1
    ) -> List[Tuple[List[int], float]]:
        """
        Get the optimized route considering current traffic conditions.
        
        Args:
            start: (latitude, longitude) of start point
            end: (latitude, longitude) of end point
            algorithm: Algorithm to use ('dijkstra', 'a_star', 'bellman_ford', etc.)
            k: Number of alternative routes to return
            
        Returns:
            List of (path, cost) tuples
        """
        # Find nearest nodes to start and end points
        start_node = ox.nearest_nodes(self.graph, start[1], start[0])
        end_node = ox.nearest_nodes(self.graph, end[1], end[0])
        
        # Create a copy of the graph with updated weights based on traffic
        traffic_graph = self.graph.copy()
        for u, v, k in traffic_graph.edges(keys=True):
            traffic_data = self.traffic_data.get((u, v, k), {})
            if traffic_data:
                # Update edge weight based on current speed
                length = traffic_graph[u][v][k].get('length', 1)
                speed = traffic_data['current_speed']
                traffic_graph[u][v][k]['weight'] = length / speed
        
        # Get routes using the specified algorithm
        if algorithm == 'a_star':
            path = nx.astar_path(traffic_graph, start_node, end_node, weight='weight')
            cost = sum(traffic_graph[path[i]][path[i+1]]['weight'] for i in range(len(path)-1))
            return [(path, cost)]
        elif algorithm == 'dijkstra':
            path = nx.dijkstra_path(traffic_graph, start_node, end_node, weight='weight')
            cost = sum(traffic_graph[path[i]][path[i+1]]['weight'] for i in range(len(path)-1))
            return [(path, cost)]
        elif algorithm == 'k_shortest':
            return list(nx.shortest_simple_paths(traffic_graph, start_node, end_node, weight='weight'))[:k]
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")
    
    def get_traffic_info(self, path: List[int]) -> Dict:
        """
        Get traffic information for a specific path.
        
        Args:
            path: List of node IDs representing the path
            
        Returns:
            Dictionary containing traffic information
        """
        traffic_info = {
            'total_distance': 0,
            'estimated_time': 0,
            'congestion_levels': [],
            'segments': []
        }
        
        for i in range(len(path)-1):
            u, v = path[i], path[i+1]
            edge_data = self.graph[u][v]
            traffic_data = self.traffic_data.get((u, v, 0), {})
            
            segment = {
                'distance': edge_data.get('length', 0),
                'current_speed': traffic_data.get('current_speed', 50),
                'congestion': traffic_data.get('congestion_level', 0),
                'street_name': edge_data.get('name', 'Unknown')
            }
            
            traffic_info['segments'].append(segment)
            traffic_info['total_distance'] += segment['distance']
            traffic_info['estimated_time'] += segment['distance'] / segment['current_speed']
            traffic_info['congestion_levels'].append(segment['congestion'])
        
        traffic_info['average_congestion'] = np.mean(traffic_info['congestion_levels'])
        return traffic_info 