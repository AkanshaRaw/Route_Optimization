import requests
import os
from typing import Dict, Optional, Tuple
import json
from datetime import datetime
import time

class TrafficAPI:
    def __init__(self, api_type: str = 'tomtom'):
        """
        Initialize traffic API integration.
        
        Args:
            api_type: Type of API to use ('tomtom', 'here', 'google')
        """
        self.api_type = api_type
        self.api_key = os.getenv(f'{api_type.upper()}_API_KEY')
        self.base_urls = {
            'tomtom': 'https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json',
            'here': 'https://traffic.ls.hereapi.com/traffic/6.2/flow.json',
            'google': 'https://roads.googleapis.com/v1/snapToRoads'
        }
        
    def get_traffic_data(self, bbox: Tuple[float, float, float, float]) -> Dict:
        """
        Get real-time traffic data for a bounding box.
        
        Args:
            bbox: Tuple of (north, south, east, west) coordinates
            
        Returns:
            Dictionary containing traffic data
        """
        if self.api_type == 'tomtom':
            return self._get_tomtom_traffic(bbox)
        elif self.api_type == 'here':
            return self._get_here_traffic(bbox)
        elif self.api_type == 'google':
            return self._get_google_traffic(bbox)
        else:
            raise ValueError(f"Unsupported API type: {self.api_type}")
    
    def _get_tomtom_traffic(self, bbox: Tuple[float, float, float, float]) -> Dict:
        """Get traffic data from TomTom API."""
        params = {
            'key': self.api_key,
            'bbox': f"{bbox[1]},{bbox[2]},{bbox[0]},{bbox[3]}",
            'unit': 'KMPH'
        }
        
        try:
            response = requests.get(self.base_urls['tomtom'], params=params)
            response.raise_for_status()
            data = response.json()
            
            # Process TomTom specific response
            traffic_data = {}
            for flow in data.get('flowSegmentData', {}).get('flowSegmentData', []):
                coordinates = flow.get('coordinates', {}).get('coordinate', [])
                for coord in coordinates:
                    point = (coord['latitude'], coord['longitude'])
                    traffic_data[point] = {
                        'speed': flow.get('currentSpeed', 0),
                        'free_flow_speed': flow.get('freeFlowSpeed', 0),
                        'congestion': flow.get('currentTravelTime', 0) / flow.get('freeFlowTravelTime', 1),
                        'timestamp': datetime.now().isoformat()
                    }
            return traffic_data
            
        except Exception as e:
            print(f"Error fetching TomTom traffic data: {str(e)}")
            return {}
    
    def _get_here_traffic(self, bbox: Tuple[float, float, float, float]) -> Dict:
        """Get traffic data from HERE API."""
        params = {
            'apiKey': self.api_key,
            'bbox': f"{bbox[1]},{bbox[2]},{bbox[0]},{bbox[3]}",
            'responseattributes': 'sh,fc'
        }
        
        try:
            response = requests.get(self.base_urls['here'], params=params)
            response.raise_for_status()
            data = response.json()
            
            # Process HERE specific response
            traffic_data = {}
            for flow in data.get('RWS', [])[0].get('RW', []):
                for segment in flow.get('FIS', [])[0].get('FI', []):
                    coordinates = segment.get('SHP', [])[0].get('value', [])
                    for coord in coordinates:
                        point = (coord['lat'], coord['lon'])
                        traffic_data[point] = {
                            'speed': segment.get('CF', [{}])[0].get('SU', 0),
                            'congestion': segment.get('CF', [{}])[0].get('JF', 0) / 10.0,
                            'timestamp': datetime.now().isoformat()
                        }
            return traffic_data
            
        except Exception as e:
            print(f"Error fetching HERE traffic data: {str(e)}")
            return {}
    
    def _get_google_traffic(self, bbox: Tuple[float, float, float, float]) -> Dict:
        """Get traffic data from Google Roads API."""
        # Note: Google Roads API has limited traffic data
        # This is a simplified implementation
        params = {
            'key': self.api_key,
            'path': f"{bbox[1]},{bbox[2]}|{bbox[0]},{bbox[3]}",
            'interpolate': 'true'
        }
        
        try:
            response = requests.get(self.base_urls['google'], params=params)
            response.raise_for_status()
            data = response.json()
            
            # Process Google specific response
            traffic_data = {}
            for point in data.get('snappedPoints', []):
                location = point.get('location', {})
                point_coords = (location.get('latitude'), location.get('longitude'))
                traffic_data[point_coords] = {
                    'speed': point.get('speed', 0),
                    'timestamp': datetime.now().isoformat()
                }
            return traffic_data
            
        except Exception as e:
            print(f"Error fetching Google traffic data: {str(e)}")
            return {} 