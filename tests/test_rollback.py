"""
Tests for rollback operations in LogiMaster.
Tests rollback_load method functionality.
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
def initialized_master(tmp_path):
    """Create an initialized LogiMaster with database."""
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
    
    master = LogiMaster.get_instance()
    master.initialize(str(db_path))
    return master


def test_rollback_load_removes_packages(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load removes packages from stack and truck."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    packages = [
        Package.create(10.0, "City-1"),
        Package.create(20.0, "City-2"),
        Package.create(30.0, "City-3"),
    ]
    
    for pkg in packages:
        truck.add_package(pkg)
        master.loading_stack.append(pkg)
    
    # Rollback 2 packages
    removed = master.rollback_load(truck, 2)
    
    assert len(removed) == 2
    assert len(master.loading_stack) == 1
    assert len(truck.packages) == 1


def test_rollback_load_lifo_order(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load removes packages in LIFO order."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    pkg1 = Package.create(10.0, "City-1")
    pkg2 = Package.create(20.0, "City-2")
    pkg3 = Package.create(30.0, "City-3")
    
    truck.add_package(pkg1)
    master.loading_stack.append(pkg1)
    truck.add_package(pkg2)
    master.loading_stack.append(pkg2)
    truck.add_package(pkg3)
    master.loading_stack.append(pkg3)
    
    # Rollback 2 packages
    removed = master.rollback_load(truck, 2)
    
    # Should remove in LIFO order: pkg3, then pkg2
    assert removed[0] is pkg3
    assert removed[1] is pkg2
    assert master.loading_stack[0] is pkg1


def test_rollback_load_updates_truck_state(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load updates truck current load."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    packages = [
        Package.create(10.0, "City-1"),
        Package.create(20.0, "City-2"),
        Package.create(30.0, "City-3"),
    ]
    
    for pkg in packages:
        truck.add_package(pkg)
        master.loading_stack.append(pkg)
    
    initial_load = truck.current_load
    assert initial_load == 60.0
    
    # Rollback 2 packages (30 + 20 = 50)
    removed = master.rollback_load(truck, 2)
    
    assert truck.current_load == 10.0
    assert truck.get_available_capacity() == 190.0


def test_rollback_load_logs_to_database(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load logs operations to database."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    packages = [
        Package.create(10.0, "City-1"),
        Package.create(20.0, "City-2"),
    ]
    
    for pkg in packages:
        truck.add_package(pkg)
        master.loading_stack.append(pkg)
    
    # Rollback 2 packages
    removed = master.rollback_load(truck, 2)
    
    # Verify database logs
    cursor = master.db_connection.connection.cursor()
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE operation_type = 'rollback'
        ORDER BY timestamp
    """)
    
    logs = cursor.fetchall()
    assert len(logs) == 2
    
    # Verify tracking IDs match removed packages
    log_tracking_ids = {log['tracking_id'] for log in logs}
    removed_tracking_ids = {pkg.tracking_id for pkg in removed}
    assert log_tracking_ids == removed_tracking_ids


def test_rollback_load_handles_n_greater_than_stack_size(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load handles N > stack size."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load 2 packages
    packages = [
        Package.create(10.0, "City-1"),
        Package.create(20.0, "City-2"),
    ]
    
    for pkg in packages:
        truck.add_package(pkg)
        master.loading_stack.append(pkg)
    
    # Try to rollback 5 packages (more than available)
    removed = master.rollback_load(truck, 5)
    
    # Should only remove 2 packages (all available)
    assert len(removed) == 2
    assert len(master.loading_stack) == 0
    assert len(truck.packages) == 0
    assert truck.current_load == 0.0


def test_rollback_load_handles_empty_stack(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load handles empty stack."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Try to rollback from empty stack
    removed = master.rollback_load(truck, 3)
    
    assert len(removed) == 0
    assert len(master.loading_stack) == 0


def test_rollback_load_handles_zero_n(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load handles N = 0."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    pkg = Package.create(10.0, "City-1")
    truck.add_package(pkg)
    master.loading_stack.append(pkg)
    
    # Rollback 0 packages
    removed = master.rollback_load(truck, 0)
    
    assert len(removed) == 0
    assert len(master.loading_stack) == 1
    assert len(truck.packages) == 1


def test_rollback_load_handles_negative_n(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load handles negative N."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    pkg = Package.create(10.0, "City-1")
    truck.add_package(pkg)
    master.loading_stack.append(pkg)
    
    # Rollback negative number
    removed = master.rollback_load(truck, -5)
    
    assert len(removed) == 0
    assert len(master.loading_stack) == 1
    assert len(truck.packages) == 1


def test_rollback_load_maintains_consistency(reset_singleton, initialized_master):
    """Unit test: Verify rollback_load maintains stack-truck consistency."""
    master = initialized_master
    truck = Truck("TRUCK-001", 200.0)
    
    # Create and load packages
    packages = [
        Package.create(10.0, "City-1"),
        Package.create(20.0, "City-2"),
        Package.create(30.0, "City-3"),
    ]
    
    for pkg in packages:
        truck.add_package(pkg)
        master.loading_stack.append(pkg)
    
    # Rollback 1 package
    master.rollback_load(truck, 1)
    
    # Verify consistency: stack and truck should have same packages
    assert len(master.loading_stack) == len(truck.packages)
    assert all(pkg in truck.packages for pkg in master.loading_stack)
    
    # Verify truck load matches sum of package sizes
    expected_load = sum(pkg.size for pkg in truck.packages)
    assert truck.current_load == expected_load


# Property-based tests

from hypothesis import given, strategies as st, settings
import tempfile
import os


# Feature: warehouse-orchestration, Property 12: LIFO rollback ordering
# Validates: Requirements 5.1
@given(
    st.lists(
        st.floats(min_value=1.0, max_value=100.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=20
    ),
    st.integers(min_value=1, max_value=20)
)
@settings(max_examples=100)
def test_property_lifo_rollback_ordering(package_sizes, n):
    """
    Property 12: LIFO rollback ordering
    
    For any rollback operation with parameter N, the N removed packages should be 
    the last N packages added to the loading stack, in reverse order of addition.
    
    Validates: Requirements 5.1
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
            
            # Insert a sample bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 1000.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create a truck with sufficient capacity
            total_size = sum(package_sizes)
            truck = Truck("TRUCK-001", total_size + 100.0)
            
            # Create packages and add them to truck and loading stack
            packages = []
            for i, size in enumerate(package_sizes):
                pkg = Package.create(size, f"City-{i}")
                packages.append(pkg)
                truck.add_package(pkg)
                master.loading_stack.append(pkg)
            
            # Determine how many packages to actually remove
            num_to_remove = min(n, len(packages))
            
            # Perform rollback
            removed = master.rollback_load(truck, n)
            
            # Verify LIFO ordering: removed packages should be the last N in reverse order
            expected_removed = packages[-num_to_remove:][::-1]  # Last N packages, reversed
            
            assert len(removed) == num_to_remove, \
                f"Should remove {num_to_remove} packages, removed {len(removed)}"
            
            assert removed == expected_removed, \
                "Removed packages should be the last N packages in reverse order (LIFO)"
            
            # Verify remaining packages in stack are the first (len - N) packages
            expected_remaining = packages[:-num_to_remove] if num_to_remove > 0 else packages
            assert master.loading_stack == expected_remaining, \
                "Remaining packages in stack should be the first packages"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 13: Rollback consistency invariant
# Validates: Requirements 5.2, 5.4
@given(
    st.lists(
        st.floats(min_value=1.0, max_value=100.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=20
    ),
    st.integers(min_value=0, max_value=20)
)
@settings(max_examples=100)
def test_property_rollback_consistency(package_sizes, n):
    """
    Property 13: Rollback consistency invariant
    
    For any rollback operation, the loading stack contents should exactly match 
    the truck's package list, and the truck's current load should equal the sum 
    of package sizes in the stack.
    
    Validates: Requirements 5.2, 5.4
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
            
            # Insert a sample bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 1000.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create a truck with sufficient capacity
            total_size = sum(package_sizes)
            truck = Truck("TRUCK-001", total_size + 100.0)
            
            # Create packages and add them to truck and loading stack
            for i, size in enumerate(package_sizes):
                pkg = Package.create(size, f"City-{i}")
                truck.add_package(pkg)
                master.loading_stack.append(pkg)
            
            # Perform rollback
            master.rollback_load(truck, n)
            
            # Verify consistency: loading stack should match truck's package list
            assert len(master.loading_stack) == len(truck.packages), \
                f"Loading stack size ({len(master.loading_stack)}) should match truck packages size ({len(truck.packages)})"
            
            assert master.loading_stack == truck.packages, \
                "Loading stack contents should exactly match truck's package list"
            
            # Verify truck's current load equals sum of package sizes in stack
            expected_load = sum(pkg.size for pkg in master.loading_stack)
            assert abs(truck.current_load - expected_load) < 0.01, \
                f"Truck current load ({truck.current_load}) should equal sum of package sizes ({expected_load})"
            
            # Verify each package in stack is also in truck
            for pkg in master.loading_stack:
                assert pkg in truck.packages, \
                    f"Package {pkg.tracking_id} in loading stack should also be in truck"
            
            # Verify each package in truck is also in stack
            for pkg in truck.packages:
                assert pkg in master.loading_stack, \
                    f"Package {pkg.tracking_id} in truck should also be in loading stack"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 14: Database logging for rollbacks
# Validates: Requirements 5.3
@given(
    st.lists(
        st.floats(min_value=1.0, max_value=100.0, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=20
    ),
    st.integers(min_value=1, max_value=20)
)
@settings(max_examples=100)
def test_property_rollback_logging(package_sizes, n):
    """
    Property 14: Database logging for rollbacks
    
    For any rollback operation, all removed packages should have rollback records 
    in the Shipment Log table with timestamp and rollback status.
    
    Validates: Requirements 5.3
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
            
            # Insert a sample bin
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                ('BIN-001', 1000.0, 'A1', 'available')
            )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create a truck with sufficient capacity
            total_size = sum(package_sizes)
            truck = Truck("TRUCK-001", total_size + 100.0)
            
            # Create packages and add them to truck and loading stack
            packages = []
            for i, size in enumerate(package_sizes):
                pkg = Package.create(size, f"City-{i}")
                packages.append(pkg)
                truck.add_package(pkg)
                master.loading_stack.append(pkg)
            
            # Determine how many packages will actually be removed
            num_to_remove = min(n, len(packages))
            
            # Get tracking IDs of packages that will be removed (last N packages)
            expected_removed_tracking_ids = {pkg.tracking_id for pkg in packages[-num_to_remove:]}
            
            # Perform rollback
            removed = master.rollback_load(truck, n)
            
            # Verify database logs exist for all removed packages
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM ShipmentLogs 
                WHERE operation_type = 'rollback'
            """)
            
            rollback_logs = cursor.fetchall()
            
            # Verify correct number of log entries
            assert len(rollback_logs) == num_to_remove, \
                f"Should have {num_to_remove} rollback log entries, found {len(rollback_logs)}"
            
            # Verify all removed packages have log entries
            logged_tracking_ids = {log['tracking_id'] for log in rollback_logs}
            assert logged_tracking_ids == expected_removed_tracking_ids, \
                "All removed packages should have rollback log entries"
            
            # Verify each log entry has correct status and timestamp
            for log in rollback_logs:
                assert log['status'] == 'rolled_back', \
                    f"Log entry status should be 'rolled_back', got '{log['status']}'"
                
                assert log['operation_type'] == 'rollback', \
                    f"Log entry operation_type should be 'rollback', got '{log['operation_type']}'"
                
                assert log['timestamp'] is not None, \
                    "Log entry should have a timestamp"
                
                assert log['bin_id'] is None, \
                    "Rollback log should not have bin_id"
                
                assert log['truck_id'] is None, \
                    "Rollback log should not have truck_id"
            
            conn.close()
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()
