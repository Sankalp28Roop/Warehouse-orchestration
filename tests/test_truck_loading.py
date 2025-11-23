"""
Tests for truck loading functionality.
Tests backtracking algorithm and load_truck method.
"""

import pytest
import sqlite3
from logimaster import LogiMaster
from models import Package, Truck
from database.schema import DatabaseSchema


@pytest.fixture
def reset_singleton():
    """Reset singleton instance before and after each test."""
    LogiMaster.reset_instance()
    yield
    LogiMaster.reset_instance()


@pytest.fixture
def db_with_bins(tmp_path):
    """Create a test database with sample bin configuration."""
    db_path = tmp_path / "test.db"
    conn = sqlite3.connect(str(db_path))
    DatabaseSchema.create_schema(conn)
    
    # Insert sample bins
    cursor = conn.cursor()
    bins = [
        ('BIN-001', 50.0, 'A1', 'available'),
        ('BIN-002', 100.0, 'A2', 'available'),
    ]
    cursor.executemany(
        "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
        bins
    )
    conn.commit()
    conn.close()
    
    return str(db_path)


def test_load_truck_basic(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck loads packages within capacity."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-001", 100.0)
    packages = [
        Package.create(30.0, "New York"),
        Package.create(40.0, "Boston"),
        Package.create(20.0, "Chicago"),
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Should load packages that fit within capacity
    assert len(loaded) > 0
    assert truck.current_load <= truck.max_capacity
    assert all(pkg in truck.packages for pkg in loaded)


def test_load_truck_respects_capacity(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck respects truck capacity constraint."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-002", 50.0)
    packages = [
        Package.create(30.0, "New York"),
        Package.create(40.0, "Boston"),
        Package.create(25.0, "Chicago"),
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Total load should not exceed capacity
    assert truck.current_load <= 50.0
    total_size = sum(pkg.size for pkg in loaded)
    assert total_size <= 50.0


def test_load_truck_updates_loading_stack(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck updates loading stack."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-003", 100.0)
    packages = [
        Package.create(30.0, "New York"),
        Package.create(40.0, "Boston"),
    ]
    
    initial_stack_size = len(master.loading_stack)
    loaded = master.load_truck(truck, packages)
    
    # Loading stack should be updated
    assert len(master.loading_stack) == initial_stack_size + len(loaded)
    # Loaded packages should be in the stack
    for pkg in loaded:
        assert pkg in master.loading_stack


def test_load_truck_logs_to_database(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck logs all loaded packages to database."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-004", 100.0)
    packages = [
        Package.create(30.0, "New York"),
        Package.create(40.0, "Boston"),
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Verify database logs exist for loaded packages
    cursor = master.db_connection.connection.cursor()
    for pkg in loaded:
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ? AND truck_id = ? AND operation_type = 'truck_loading'
        """, (pkg.tracking_id, truck.truck_id))
        
        log_entry = cursor.fetchone()
        assert log_entry is not None
        assert log_entry['status'] == 'loaded'


def test_load_truck_fragile_bundle_all_or_nothing(reset_singleton, db_with_bins):
    """Unit test: Verify fragile bundles are loaded together or not at all."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-005", 60.0)
    
    # Create a fragile bundle that fits
    bundle_id = "FRAGILE-001"
    packages = [
        Package.create(20.0, "New York", bundle_id),
        Package.create(25.0, "New York", bundle_id),
        Package.create(10.0, "Boston"),  # Non-fragile
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Check if fragile bundle packages are loaded
    fragile_loaded = [pkg for pkg in loaded if pkg.fragile_bundle_id == bundle_id]
    
    # Either all fragile packages are loaded or none
    if len(fragile_loaded) > 0:
        # All packages in the bundle should be loaded
        assert len(fragile_loaded) == 2
    else:
        # None of the bundle packages should be loaded
        assert len(fragile_loaded) == 0


def test_load_truck_fragile_bundle_too_large(reset_singleton, db_with_bins):
    """Unit test: Verify fragile bundle that doesn't fit is not loaded."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-006", 50.0)
    
    # Create a fragile bundle that doesn't fit together
    bundle_id = "FRAGILE-002"
    packages = [
        Package.create(30.0, "New York", bundle_id),
        Package.create(35.0, "New York", bundle_id),  # Total 65 > 50
        Package.create(10.0, "Boston"),  # Non-fragile that fits
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Fragile bundle should not be loaded
    fragile_loaded = [pkg for pkg in loaded if pkg.fragile_bundle_id == bundle_id]
    assert len(fragile_loaded) == 0
    
    # But the non-fragile package might be loaded
    non_fragile_loaded = [pkg for pkg in loaded if pkg.fragile_bundle_id is None]
    assert len(non_fragile_loaded) >= 0


def test_load_truck_empty_packages_list(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck handles empty package list."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-007", 100.0)
    packages = []
    
    loaded = master.load_truck(truck, packages)
    
    assert len(loaded) == 0
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0


def test_load_truck_all_packages_too_large(reset_singleton, db_with_bins):
    """Unit test: Verify load_truck handles case where no packages fit."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-008", 50.0)
    packages = [
        Package.create(60.0, "New York"),
        Package.create(70.0, "Boston"),
        Package.create(80.0, "Chicago"),
    ]
    
    loaded = master.load_truck(truck, packages)
    
    assert len(loaded) == 0
    assert truck.current_load == 0.0


def test_load_truck_consistency_between_stack_and_truck(reset_singleton, db_with_bins):
    """Unit test: Verify consistency between loading stack and truck state."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    truck = Truck("TRUCK-009", 100.0)
    packages = [
        Package.create(30.0, "New York"),
        Package.create(40.0, "Boston"),
        Package.create(20.0, "Chicago"),
    ]
    
    loaded = master.load_truck(truck, packages)
    
    # Verify all loaded packages are in both truck and stack
    for pkg in loaded:
        assert pkg in truck.packages
        assert pkg in master.loading_stack
    
    # Verify truck load matches sum of package sizes
    expected_load = sum(pkg.size for pkg in loaded)
    assert abs(truck.current_load - expected_load) < 0.01


# Property-based tests

from hypothesis import given, strategies as st, assume
import tempfile
import os


# Feature: warehouse-orchestration, Property 8: Truck capacity constraint
# Validates: Requirements 4.1
@given(
    st.floats(min_value=50.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # truck_capacity
    st.lists(
        st.floats(min_value=1.0, max_value=100.0, allow_nan=False, allow_infinity=False),  # package_sizes
        min_size=1,
        max_size=20
    ),
    st.lists(
        st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # destinations
        min_size=1,
        max_size=20
    )
)
def test_property_truck_capacity_constraint(truck_capacity, package_sizes, destinations):
    """
    Property 8: Truck capacity constraint
    For any truck loading operation result, the sum of all loaded package sizes should be 
    less than or equal to the truck's maximum capacity.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert a dummy bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 100.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create truck
            truck = Truck("TRUCK-TEST", truck_capacity)
            
            # Create packages (ensure we have enough destinations)
            while len(destinations) < len(package_sizes):
                destinations.append(f"City-{len(destinations)}")
            
            packages = [
                Package.create(size, destinations[i % len(destinations)])
                for i, size in enumerate(package_sizes)
            ]
            
            # Load truck
            loaded = master.load_truck(truck, packages)
            
            # Verify capacity constraint
            total_loaded_size = sum(pkg.size for pkg in loaded)
            
            assert total_loaded_size <= truck_capacity, \
                f"Total loaded size ({total_loaded_size}) exceeds truck capacity ({truck_capacity})"
            
            # Verify truck's current_load matches
            assert abs(truck.current_load - total_loaded_size) < 0.01, \
                f"Truck current_load ({truck.current_load}) doesn't match sum of package sizes ({total_loaded_size})"
            
            # Verify truck's current_load doesn't exceed capacity
            assert truck.current_load <= truck.max_capacity, \
                f"Truck current_load ({truck.current_load}) exceeds max_capacity ({truck.max_capacity})"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 9: Loading stack and truck consistency
# Validates: Requirements 4.2
@given(
    st.floats(min_value=100.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # truck_capacity
    st.lists(
        st.floats(min_value=1.0, max_value=50.0, allow_nan=False, allow_infinity=False),  # package_sizes
        min_size=1,
        max_size=15
    )
)
def test_property_loading_stack_truck_consistency(truck_capacity, package_sizes):
    """
    Property 9: Loading stack and truck consistency
    For any package added to a truck, the package should also appear in the loading stack, 
    and the truck's current load should increase by the package size.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert a dummy bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 100.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create truck
            truck = Truck("TRUCK-TEST", truck_capacity)
            
            # Create packages
            packages = [
                Package.create(size, f"City-{i}")
                for i, size in enumerate(package_sizes)
            ]
            
            # Load truck
            loaded = master.load_truck(truck, packages)
            
            # Verify consistency: all loaded packages should be in both truck and stack
            for pkg in loaded:
                assert pkg in truck.packages, \
                    f"Package {pkg.tracking_id} should be in truck.packages"
                assert pkg in master.loading_stack, \
                    f"Package {pkg.tracking_id} should be in loading_stack"
            
            # Verify truck's current_load matches sum of loaded package sizes
            expected_load = sum(pkg.size for pkg in loaded)
            assert abs(truck.current_load - expected_load) < 0.01, \
                f"Truck current_load ({truck.current_load}) should equal sum of loaded package sizes ({expected_load})"
            
            # Verify all packages in truck are in loading stack
            for pkg in truck.packages:
                assert pkg in master.loading_stack, \
                    f"All packages in truck should be in loading_stack"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 10: Fragile bundle atomicity
# Validates: Requirements 4.4
@given(
    st.floats(min_value=100.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # truck_capacity
    st.lists(
        st.tuples(
            st.floats(min_value=5.0, max_value=50.0, allow_nan=False, allow_infinity=False),  # package_size
            st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # destination
            st.one_of(st.none(), st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90)))  # fragile_bundle_id
        ),
        min_size=1,
        max_size=15
    )
)
def test_property_fragile_bundle_atomicity(truck_capacity, package_specs):
    """
    Property 10: Fragile bundle atomicity
    For any fragile bundle, either all packages in the bundle are loaded on the same truck, 
    or none of them are loaded on that truck.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert a dummy bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 100.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create truck
            truck = Truck("TRUCK-TEST", truck_capacity)
            
            # Create packages from specs
            packages = [
                Package.create(size, dest, bundle_id)
                for size, dest, bundle_id in package_specs
            ]
            
            # Build fragile bundle mapping
            fragile_bundles = {}
            for pkg in packages:
                if pkg.fragile_bundle_id:
                    if pkg.fragile_bundle_id not in fragile_bundles:
                        fragile_bundles[pkg.fragile_bundle_id] = []
                    fragile_bundles[pkg.fragile_bundle_id].append(pkg)
            
            # Load truck
            loaded = master.load_truck(truck, packages)
            
            # Verify fragile bundle atomicity
            for bundle_id, bundle_packages in fragile_bundles.items():
                loaded_from_bundle = [pkg for pkg in bundle_packages if pkg in loaded]
                
                # Either all packages from the bundle are loaded, or none
                assert len(loaded_from_bundle) == 0 or len(loaded_from_bundle) == len(bundle_packages), \
                    f"Fragile bundle {bundle_id}: either all {len(bundle_packages)} packages should be loaded or none. Got {len(loaded_from_bundle)} loaded."
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 11: Database logging for truck loading
# Validates: Requirements 4.5
@given(
    st.floats(min_value=100.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # truck_capacity
    st.lists(
        st.floats(min_value=5.0, max_value=50.0, allow_nan=False, allow_infinity=False),  # package_sizes
        min_size=1,
        max_size=15
    )
)
def test_property_loading_logging(truck_capacity, package_sizes):
    """
    Property 11: Database logging for truck loading
    For any completed truck loading operation, all loaded packages should have records 
    in the Shipment Log table with the truck ID, timestamp, and status.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert a dummy bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 100.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create truck
            truck_id = "TRUCK-TEST"
            truck = Truck(truck_id, truck_capacity)
            
            # Create packages
            packages = [
                Package.create(size, f"City-{i}")
                for i, size in enumerate(package_sizes)
            ]
            
            # Load truck
            loaded = master.load_truck(truck, packages)
            
            # Verify database logging for all loaded packages
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            for pkg in loaded:
                cursor.execute("""
                    SELECT * FROM ShipmentLogs 
                    WHERE tracking_id = ? AND truck_id = ? AND operation_type = 'truck_loading'
                """, (pkg.tracking_id, truck_id))
                
                log_entry = cursor.fetchone()
                
                assert log_entry is not None, \
                    f"Package {pkg.tracking_id} should have a log entry in ShipmentLogs"
                
                assert log_entry['truck_id'] == truck_id, \
                    f"Log entry should have correct truck_id"
                
                assert log_entry['status'] == 'loaded', \
                    f"Log entry should have status 'loaded'"
                
                assert log_entry['timestamp'] is not None, \
                    f"Log entry should have a timestamp"
            
            conn.close()
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()
