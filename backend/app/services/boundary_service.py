"""
Boundary validation and point-in-polygon detection service.
Supports GEOJSON and CAPTURED_POINTS boundary types.
NO RADIUS support - radius has been removed from the system.
"""

from typing import List, Dict, Any
from shapely.geometry import shape, Point, Polygon
from fastapi import HTTPException


def validate_geojson(geojson_data: dict) -> bool:
    """
    Validate GeoJSON Polygon structure.
    
    Args:
        geojson_data: GeoJSON object with type and coordinates
        
    Returns:
        True if valid
        
    Raises:
        HTTPException: If validation fails
    """
    try:
        # Check type
        if geojson_data.get("type") != "Polygon":
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": "GeoJSON type must be 'Polygon'"
                }
            )
        
        # Check coordinates exist
        coordinates = geojson_data.get("coordinates")
        if not coordinates or not isinstance(coordinates, list):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": "GeoJSON must have coordinates array"
                }
            )
        
        # Validate with shapely (will raise if invalid)
        polygon = shape(geojson_data)
        
        # Check if valid polygon
        if not polygon.is_valid:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": f"Invalid GeoJSON polygon: {polygon.is_valid}"
                }
            )
        
        return True
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "INVALID_BOUNDARY",
                "message": f"GeoJSON validation error: {str(e)}"
            }
        )


def validate_captured_points(points: List[Dict[str, float]]) -> bool:
    """
    Validate captured GPS points.
    
    Args:
        points: List of point dicts with latitude/longitude
        
    Returns:
        True if valid
        
    Raises:
        HTTPException: If validation fails
    """
    if not points or len(points) < 3:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "INVALID_BOUNDARY",
                "message": "At least 3 GPS points required to form a boundary"
            }
        )
    
    # Validate each point
    for i, point in enumerate(points):
        if "latitude" not in point or "longitude" not in point:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": f"Point {i} missing latitude or longitude"
                }
            )
        
        lat = point["latitude"]
        lng = point["longitude"]
        
        if not (-90 <= lat <= 90):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": f"Point {i} latitude must be between -90 and 90, got {lat}"
                }
            )
        
        if not (-180 <= lng <= 180):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "INVALID_BOUNDARY",
                    "message": f"Point {i} longitude must be between -180 and 180, got {lng}"
                }
            )
    
    return True


def convert_captured_points_to_geojson(points: List[Dict[str, float]]) -> dict:
    """
    Convert captured GPS points to GeoJSON Polygon.
    
    Args:
        points: List of point dicts with latitude/longitude
        
    Returns:
        GeoJSON Polygon object
    """
    # Convert to GeoJSON coordinates (lng, lat order)
    coordinates = [[p["longitude"], p["latitude"]] for p in points]
    
    # Close the ring (first point = last point)
    if coordinates[0] != coordinates[-1]:
        coordinates.append(coordinates[0])
    
    return {
        "type": "Polygon",
        "coordinates": [coordinates]  # Exterior ring
    }


def point_in_geojson(lat: float, lng: float, geojson_data: dict) -> bool:
    """
    Check if a point is inside a GeoJSON polygon using shapely.
    
    Args:
        lat: Latitude in decimal degrees
        lng: Longitude in decimal degrees
        geojson_data: GeoJSON Polygon object
        
    Returns:
        True if point is inside polygon, False otherwise
    """
    try:
        # Create shapely polygon from GeoJSON
        polygon = shape(geojson_data)
        
        # Create point (shapely uses lng, lat order)
        point = Point(lng, lat)
        
        # Check if point is inside polygon
        return polygon.contains(point)
        
    except Exception as e:
        # If any error occurs, treat as outside for safety
        print(f"Error in point_in_geojson: {e}")
        return False


def point_in_captured_points(lat: float, lng: float, points: List[Dict[str, float]]) -> bool:
    """
    Check if a point is inside a polygon formed by captured GPS points.
    
    Args:
        lat: Latitude in decimal degrees
        lng: Longitude in decimal degrees
        points: List of point dicts with latitude/longitude
        
    Returns:
        True if point is inside polygon, False otherwise
    """
    try:
        # Convert points to coordinates (lng, lat order for shapely)
        coordinates = [(p["longitude"], p["latitude"]) for p in points]
        
        # Create polygon
        polygon = Polygon(coordinates)
        
        # Create point
        point = Point(lng, lat)
        
        # Check if point is inside polygon
        return polygon.contains(point)
        
    except Exception as e:
        # If any error occurs, treat as outside for safety
        print(f"Error in point_in_captured_points: {e}")
        return False


def calculate_distance_to_boundary(lat: float, lng: float, geojson_data: dict) -> float:
    """
    Distance in meters from a point to the venue: 0 inside it, otherwise to its
    nearest edge.
    
    The polygon is laid out in meters around the point, using the WGS84 earth
    shape at that latitude. Measuring in degrees instead picks the wrong nearest
    edge, because a degree of longitude is shorter than a degree of latitude.
    """
    from math import cos, radians, sin, sqrt
    from shapely.ops import transform
    
    try:
        equator_radius = 6378137.0
        eccentricity_squared = 0.00669437999014
        phi = radians(lat)
        curve = 1 - eccentricity_squared * sin(phi) ** 2
        meters_per_lat = radians(1) * equator_radius * (1 - eccentricity_squared) / curve ** 1.5
        meters_per_lng = radians(1) * equator_radius * cos(phi) / sqrt(curve)
        
        venue = transform(
            lambda x, y, z=None: ((x - lng) * meters_per_lng, (y - lat) * meters_per_lat),
            shape(geojson_data)
        )
        return venue.distance(Point(0, 0))
        
    except Exception as e:
        print(f"Error calculating distance to boundary: {e}")
        # Return 0 if calculation fails (point assumed at boundary)
        return 0.0
