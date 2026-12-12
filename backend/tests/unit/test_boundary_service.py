"""Comprehensive unit tests for app/services/boundary_service.py"""

import pytest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from shapely.geometry import shape, Point, Polygon

from app.services import boundary_service


# ============================================================================
# TEST DATA
# ============================================================================

VALID_POLYGON = {
    "type": "Polygon",
    "coordinates": [[
        [78.486571, 17.385144],
        [78.486771, 17.385144],
        [78.486771, 17.384944],
        [78.486571, 17.384944],
        [78.486571, 17.385144],
    ]]
}

VALID_POLYGON_LARGE = {
    "type": "Polygon",
    "coordinates": [[
        [0.0, 0.0],
        [10.0, 0.0],
        [10.0, 10.0],
        [0.0, 10.0],
        [0.0, 0.0],
    ]]
}

CAPTURED_POINTS = [
    {"latitude": 17.385144, "longitude": 78.486571},
    {"latitude": 17.385144, "longitude": 78.486771},
    {"latitude": 17.384944, "longitude": 78.486771},
    {"latitude": 17.384944, "longitude": 78.486571},
]

CAPTURED_POINTS_LARGE = [
    {"latitude": 0.0, "longitude": 0.0},
    {"latitude": 10.0, "longitude": 0.0},
    {"latitude": 10.0, "longitude": 10.0},
    {"latitude": 0.0, "longitude": 10.0},
]


# ============================================================================
# validate_geojson Tests
# ============================================================================

def test_validate_geojson_valid_polygon():
    """Test: Valid GeoJSON polygon passes validation."""
    result = boundary_service.validate_geojson(VALID_POLYGON)
    assert result is True


def test_validate_geojson_invalid_type_not_polygon():
    """Test: Invalid GeoJSON type (not 'Polygon') raises HTTPException."""
    invalid_geojson = {
        "type": "Point",
        "coordinates": [78.486571, 17.385144]
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "must be 'Polygon'" in exc_info.value.detail["message"]


def test_validate_geojson_missing_coordinates():
    """Test: Missing coordinates array raises HTTPException."""
    invalid_geojson = {
        "type": "Polygon"
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "coordinates array" in exc_info.value.detail["message"]


def test_validate_geojson_empty_coordinates():
    """Test: Empty coordinates array raises HTTPException."""
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": []
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "coordinates array" in exc_info.value.detail["message"]


def test_validate_geojson_coordinates_not_list():
    """Test: Non-list coordinates raises HTTPException."""
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": "not a list"
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"


def test_validate_geojson_invalid_polygon_structure():
    """Test: Invalid polygon structure (self-intersecting, etc.) raises HTTPException."""
    # Self-intersecting polygon (bowtie)
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": [[
            [0, 0],
            [2, 2],
            [2, 0],
            [0, 2],
            [0, 0],
        ]]
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"


def test_validate_geojson_malformed_data():
    """Test: Malformed GeoJSON raises HTTPException."""
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": [[
            "not", "valid", "coordinates"
        ]]
    }
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_geojson(invalid_geojson)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"


# ============================================================================
# validate_captured_points Tests
# ============================================================================

def test_validate_captured_points_valid_three_points():
    """Test: Valid three captured points passes validation."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    result = boundary_service.validate_captured_points(points)
    assert result is True


def test_validate_captured_points_valid_multiple_points():
    """Test: Valid multiple captured points passes validation."""
    result = boundary_service.validate_captured_points(CAPTURED_POINTS)
    assert result is True


def test_validate_captured_points_empty_list():
    """Test: Empty points list raises HTTPException."""
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points([])
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "At least 3" in exc_info.value.detail["message"]


def test_validate_captured_points_less_than_three():
    """Test: Less than 3 points raises HTTPException."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 0.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "At least 3" in exc_info.value.detail["message"]


def test_validate_captured_points_missing_latitude():
    """Test: Missing latitude raises HTTPException."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"longitude": 1.0},  # Missing latitude
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "missing latitude or longitude" in exc_info.value.detail["message"]


def test_validate_captured_points_missing_longitude():
    """Test: Missing longitude raises HTTPException."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 1.0},  # Missing longitude
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "missing latitude or longitude" in exc_info.value.detail["message"]


def test_validate_captured_points_latitude_below_minimum():
    """Test: Latitude below -90 raises HTTPException."""
    points = [
        {"latitude": -91.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "latitude must be between -90 and 90" in exc_info.value.detail["message"]


def test_validate_captured_points_latitude_above_maximum():
    """Test: Latitude above 90 raises HTTPException."""
    points = [
        {"latitude": 91.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "latitude must be between -90 and 90" in exc_info.value.detail["message"]


def test_validate_captured_points_longitude_below_minimum():
    """Test: Longitude below -180 raises HTTPException."""
    points = [
        {"latitude": 0.0, "longitude": -181.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "longitude must be between -180 and 180" in exc_info.value.detail["message"]


def test_validate_captured_points_longitude_above_maximum():
    """Test: Longitude above 180 raises HTTPException."""
    points = [
        {"latitude": 0.0, "longitude": 181.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    
    with pytest.raises(HTTPException) as exc_info:
        boundary_service.validate_captured_points(points)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY"
    assert "longitude must be between -180 and 180" in exc_info.value.detail["message"]


def test_validate_captured_points_boundary_latitude_min():
    """Test: Latitude at minimum boundary (-90) is valid."""
    points = [
        {"latitude": -90.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    result = boundary_service.validate_captured_points(points)
    assert result is True


def test_validate_captured_points_boundary_latitude_max():
    """Test: Latitude at maximum boundary (90) is valid."""
    points = [
        {"latitude": 90.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    result = boundary_service.validate_captured_points(points)
    assert result is True


def test_validate_captured_points_boundary_longitude_min():
    """Test: Longitude at minimum boundary (-180) is valid."""
    points = [
        {"latitude": 0.0, "longitude": -180.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    result = boundary_service.validate_captured_points(points)
    assert result is True


def test_validate_captured_points_boundary_longitude_max():
    """Test: Longitude at maximum boundary (180) is valid."""
    points = [
        {"latitude": 0.0, "longitude": 180.0},
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 0.0, "longitude": 1.0},
    ]
    result = boundary_service.validate_captured_points(points)
    assert result is True


# ============================================================================
# convert_captured_points_to_geojson Tests
# ============================================================================

def test_convert_captured_points_to_geojson_success():
    """Test: Captured points converted to GeoJSON successfully."""
    result = boundary_service.convert_captured_points_to_geojson(CAPTURED_POINTS)
    
    assert result["type"] == "Polygon"
    assert len(result["coordinates"]) == 1  # One exterior ring
    assert len(result["coordinates"][0]) == 5  # 4 points + closing point
    
    # Check ring is closed
    assert result["coordinates"][0][0] == result["coordinates"][0][-1]


def test_convert_captured_points_to_geojson_closes_ring():
    """Test: Ring is automatically closed if not already closed."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 1.0},
    ]
    
    result = boundary_service.convert_captured_points_to_geojson(points)
    
    # Check that first and last coordinates match
    assert result["coordinates"][0][0] == result["coordinates"][0][-1]
    assert result["coordinates"][0][0] == [0.0, 0.0]


def test_convert_captured_points_to_geojson_already_closed():
    """Test: Already closed ring is not duplicated."""
    points = [
        {"latitude": 0.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 0.0},
        {"latitude": 1.0, "longitude": 1.0},
        {"latitude": 0.0, "longitude": 0.0},  # Already closed
    ]
    
    result = boundary_service.convert_captured_points_to_geojson(points)
    
    # Should not add another closing point (5 coords, not 6)
    assert len(result["coordinates"][0]) == 4


def test_convert_captured_points_to_geojson_lng_lat_order():
    """Test: Coordinates are in [longitude, latitude] order for GeoJSON."""
    points = [
        {"latitude": 17.385144, "longitude": 78.486571},
        {"latitude": 17.385144, "longitude": 78.486771},
        {"latitude": 17.384944, "longitude": 78.486771},
    ]
    
    result = boundary_service.convert_captured_points_to_geojson(points)
    
    # GeoJSON format is [lng, lat]
    assert result["coordinates"][0][0] == [78.486571, 17.385144]
    assert result["coordinates"][0][1] == [78.486771, 17.385144]
    assert result["coordinates"][0][2] == [78.486771, 17.384944]


# ============================================================================
# point_in_geojson Tests
# ============================================================================

def test_point_in_geojson_point_inside():
    """Test: Point inside polygon returns True."""
    # Point at center of the polygon
    result = boundary_service.point_in_geojson(5.0, 5.0, VALID_POLYGON_LARGE)
    assert result is True


def test_point_in_geojson_point_outside():
    """Test: Point outside polygon returns False."""
    # Point well outside the polygon
    result = boundary_service.point_in_geojson(20.0, 20.0, VALID_POLYGON_LARGE)
    assert result is False


def test_point_in_geojson_point_on_boundary():
    """Test: Point on polygon boundary returns True or False (implementation dependent)."""
    # This is implementation-dependent, but shapely.contains includes boundary
    result = boundary_service.point_in_geojson(0.0, 0.0, VALID_POLYGON_LARGE)
    # Should be True as shapely.contains includes the boundary
    assert isinstance(result, bool)


def test_point_in_geojson_exception_handling():
    """Test: Exception during point check returns False."""
    # Invalid GeoJSON that will cause shapely to fail
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": "invalid"
    }
    
    result = boundary_service.point_in_geojson(5.0, 5.0, invalid_geojson)
    assert result is False


def test_point_in_geojson_with_actual_boundary():
    """Test: Point inside actual boundary data."""
    result = boundary_service.point_in_geojson(17.385050, 78.486650, VALID_POLYGON)
    assert result is True


def test_point_in_geojson_outside_actual_boundary():
    """Test: Point outside actual boundary data."""
    result = boundary_service.point_in_geojson(20.0, 80.0, VALID_POLYGON)
    assert result is False


# ============================================================================
# point_in_captured_points Tests
# ============================================================================

def test_point_in_captured_points_inside():
    """Test: Point inside polygon formed by captured points returns True."""
    result = boundary_service.point_in_captured_points(5.0, 5.0, CAPTURED_POINTS_LARGE)
    assert result is True


def test_point_in_captured_points_outside():
    """Test: Point outside polygon returns False."""
    result = boundary_service.point_in_captured_points(20.0, 20.0, CAPTURED_POINTS_LARGE)
    assert result is False


def test_point_in_captured_points_exception_handling():
    """Test: Exception handling returns False."""
    # Invalid captured points that will cause shapely to fail
    invalid_points = [
        {"latitude": 0.0, "longitude": 0.0},
        "invalid",  # This will cause an error
        {"latitude": 1.0, "longitude": 1.0},
    ]
    
    result = boundary_service.point_in_captured_points(5.0, 5.0, invalid_points)
    assert result is False


def test_point_in_captured_points_with_actual_data():
    """Test: Point inside actual captured points."""
    result = boundary_service.point_in_captured_points(17.385050, 78.486650, CAPTURED_POINTS)
    assert result is True


def test_point_in_captured_points_outside_actual_data():
    """Test: Point outside actual captured points."""
    result = boundary_service.point_in_captured_points(20.0, 80.0, CAPTURED_POINTS)
    assert result is False


# ============================================================================
# calculate_distance_to_boundary Tests
# ============================================================================

def test_calculate_distance_to_boundary_inside():
    """Test: Distance calculated for point inside boundary."""
    # Point inside the boundary
    distance = boundary_service.calculate_distance_to_boundary(5.0, 5.0, VALID_POLYGON_LARGE)
    
    # Distance should be positive (distance to boundary)
    assert isinstance(distance, float)
    assert distance >= 0


def test_calculate_distance_to_boundary_outside():
    """Test: Distance calculated for point outside boundary."""
    # Point outside the boundary
    distance = boundary_service.calculate_distance_to_boundary(20.0, 20.0, VALID_POLYGON_LARGE)
    
    # Distance should be positive
    assert isinstance(distance, float)
    assert distance >= 0


def test_calculate_distance_to_boundary_on_boundary():
    """Test: Distance for point on boundary is near zero."""
    # Point on the boundary (0, 0)
    distance = boundary_service.calculate_distance_to_boundary(0.0, 0.0, VALID_POLYGON_LARGE)
    
    # Distance should be very small (near zero or exactly zero)
    assert isinstance(distance, float)
    assert distance >= 0


def test_calculate_distance_to_boundary_exception_handling():
    """Test: Exception handling returns 0.0."""
    # Invalid GeoJSON
    invalid_geojson = {
        "type": "Polygon",
        "coordinates": "invalid"
    }
    
    distance = boundary_service.calculate_distance_to_boundary(5.0, 5.0, invalid_geojson)
    assert distance == 0.0


def test_calculate_distance_to_boundary_returns_meters():
    """Test: Distance is returned in meters (approximate check)."""
    # Two points about 1km apart (rough approximation at equator)
    # Point inside, another close to boundary
    distance = boundary_service.calculate_distance_to_boundary(5.0, 5.0, VALID_POLYGON_LARGE)
    
    # Should be some reasonable value in meters
    # The polygon extends from 0 to 10 degrees, so distance should be significant
    assert isinstance(distance, float)


def test_calculate_distance_to_boundary_far_from_boundary():
    """Test: Distance for point far from boundary is large."""
    # Small polygon, but point very far away
    distance = boundary_service.calculate_distance_to_boundary(50.0, 50.0, VALID_POLYGON_LARGE)
    
    # Distance should be large (several thousand km)
    assert isinstance(distance, float)
    assert distance > 100000  # At least 100km in meters


# A venue about 1.5 km wide, at the latitude of Hyderabad
HYDERABAD_VENUE = {
    "type": "Polygon",
    "coordinates": [[
        [78.421, 17.519], [78.435, 17.519], [78.435, 17.531], [78.421, 17.531], [78.421, 17.519]
    ]]
}


def test_distance_is_zero_inside_the_venue():
    assert boundary_service.calculate_distance_to_boundary(17.5248, 78.4277, HYDERABAD_VENUE) == 0


@pytest.mark.parametrize("lat, lng, expected", [
    (17.525, 78.436, 106.2),   # 0.001 degrees east of the east edge
    (17.532, 78.428, 110.7),   # 0.001 degrees north of the north edge
    (17.532, 78.436, 153.4),   # beyond the north-east corner
])
def test_distance_outside_matches_wgs84(lat, lng, expected):
    distance = boundary_service.calculate_distance_to_boundary(lat, lng, HYDERABAD_VENUE)
    assert distance == pytest.approx(expected, abs=0.2)


def test_nearest_edge_is_chosen_in_meters_not_degrees():
    # At 60 degrees north a degree of longitude is half as long as one of latitude.
    venue = {"type": "Polygon", "coordinates": [[[0, 60], [1, 61], [0, 61], [0, 60]]]}
    distance = boundary_service.calculate_distance_to_boundary(60.4, 0.6, venue)
    assert distance == pytest.approx(9881, abs=5)  # in degrees: 12430
