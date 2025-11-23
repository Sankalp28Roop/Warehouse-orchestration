"""
Integration tests for LogisTech warehouse orchestration system.
Tests complete end-to-end workflows across multiple components.
"""

import pytest
import sqlite3
import tempfile
import os
from datetime import datetime
from logimaster import LogiMaster
from models import Package, StorageBin, Truck
from database.schema import DatabaseSchema


@pytest.fixture
def reset_singleton():
    """Reset singleton instance before and after each test."""
    LogiMaster.reset_instance()
    yield
    LogiMaster.reset_instance()


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Initialize database schema
    conn = sqlite3.connect(db_path)
    DatabaseSchema.create_schema(conn)
    
    # Insert sample bins
    cursor = conn.cursor()
    bins = [
        ('BIN-001', 50.0, 'A1', 'available'),
        ('BIN-002', 100.0, 'A2', 'available'),
        ('BIN-003', 25.0, 'B1', 'available'),
        ('BIN-004', 75.0, 'B2', 'available'),
        ('BIN-005', 150.0, 'C1', 'available'),
    ]
    cursor.executemany(
        "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
        bins
    )
    conn.commit()
    conn.close()
    
    yield db_path
    
    # Cleanup
    if os.path.exists(db_path):
        os.unlink(db_path)


def test_complete_package_flow(reset_singleton, temp_db):
    """
    Integration test: Complete package flow from arrival to database logging.
    
    Tests the end-to-end workflow:
    1. Package arrival → Queue
    2. Queue → Bin assignment
    3. Bin assignment → Database log
    
    Validates: Requirements 1.1, 2.1, 2.2, 2.3, 3.1, 3.2
    """
    # Initialize LogiMaster
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Verify system is initialized correctly
    assert master.db_connection is not None
    assert len(master.bin_inventory) == 5
    assert len(master.conveyor_queue) == 0
    
    # Step 1: Package arrival - Create multiple packages and add to conveyor queue
    packages = [
        Package.create(20.0, "New York"),
        Package.create(45.0, "Boston"),
        Package.create(80.0, "Chicago"),
        Package.create(15.0, "Seattle"),
    ]
    
    for pkg in packages:
        master.enqueue_package(pkg)
    
    # Verify packages are in the queue
    assert len(master.conveyor_queue) == 4
    
    # Step 2: Process packages from queue and assign to bins
    assigned_bins = []
    processed_packages = []
    
    while len(master.conveyor_queue) > 0:
        # Process next package from queue (FIFO)
        pkg = master.process_next_package()
        assert pkg is not None
        processed_packages.append(pkg)
        
        # Assign package to optimal bin
        bin = master.assign_bin(pkg)
        assert bin is not None, f"Package {pkg.tracking_id} should be assigned to a bin"
        assigned_bins.append(bin)
        
        # Verify bin is marked as occupied
        assert bin.occupied is True
        assert bin.current_package is pkg
    
    # Verify all packages were processed in FIFO order
    assert processed_packages == packages
    
    # Verify queue is now empty
    assert len(master.conveyor_queue) == 0
    
    # Step 3: Verify database logging for all assignments
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    for i, pkg in enumerate(packages):
        # Query database for this package's assignment log
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ? AND operation_type = 'bin_assignment'
        """, (pkg.tracking_id,))
        
        log_entry = cursor.fetchone()
        
        # Verify log entry exists
        assert log_entry is not None, f"Log entry should exist for package {pkg.tracking_id}"
        
        # Verify log entry details
        assert log_entry['tracking_id'] == pkg.tracking_id
        assert log_entry['bin_id'] == assigned_bins[i].bin_id
        assert log_entry['status'] == 'assigned'
        assert log_entry['operation_type'] == 'bin_assignment'
        assert log_entry['timestamp'] is not None
    
    conn.close()
    
    # Verify bin allocation followed best-fit strategy
    # Package 1 (size 20.0) should be in BIN-003 (capacity 25.0) - smallest fit
    assert assigned_bins[0].bin_id == 'BIN-003'
    assert assigned_bins[0].capacity == 25.0
    
    # Package 2 (size 45.0) should be in BIN-001 (capacity 50.0) - smallest fit
    assert assigned_bins[1].bin_id == 'BIN-001'
    assert assigned_bins[1].capacity == 50.0
    
    # Package 3 (size 80.0) should be in BIN-002 (capacity 100.0) - smallest fit
    assert assigned_bins[2].bin_id == 'BIN-002'
    assert assigned_bins[2].capacity == 100.0
    
    # Package 4 (size 15.0) should be in BIN-004 (capacity 75.0) - smallest available
    assert assigned_bins[3].bin_id == 'BIN-004'
    assert assigned_bins[3].capacity == 75.0


def test_complete_package_flow_with_multiple_batches(reset_singleton, temp_db):
    """
    Integration test: Multiple batches of packages processed sequentially.
    
    Validates that the system can handle multiple rounds of package processing
    with queue operations and bin assignments.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # First batch of packages
    batch1 = [
        Package.create(20.0, "City-A"),
        Package.create(40.0, "City-B"),
    ]
    
    for pkg in batch1:
        master.enqueue_package(pkg)
    
    # Process first batch
    for pkg in batch1:
        processed = master.process_next_package()
        assert processed is pkg
        bin = master.assign_bin(processed)
        assert bin is not None
    
    # Second batch of packages
    batch2 = [
        Package.create(60.0, "City-C"),
        Package.create(10.0, "City-D"),
    ]
    
    for pkg in batch2:
        master.enqueue_package(pkg)
    
    # Process second batch
    for pkg in batch2:
        processed = master.process_next_package()
        assert processed is pkg
        bin = master.assign_bin(processed)
        assert bin is not None
    
    # Verify all packages have database logs
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM ShipmentLogs WHERE operation_type = 'bin_assignment'")
    count = cursor.fetchone()['count']
    
    assert count == 4, "Should have 4 bin assignment log entries"
    
    conn.close()


def test_complete_package_flow_with_oversized_package(reset_singleton, temp_db):
    """
    Integration test: Package flow with an oversized package that cannot be assigned.
    
    Validates that oversized packages are rejected without affecting system state.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create packages including one oversized
    packages = [
        Package.create(30.0, "City-1"),
        Package.create(200.0, "City-2"),  # Oversized - larger than all bins
        Package.create(50.0, "City-3"),
    ]
    
    for pkg in packages:
        master.enqueue_package(pkg)
    
    # Process packages
    results = []
    while len(master.conveyor_queue) > 0:
        pkg = master.process_next_package()
        bin = master.assign_bin(pkg)
        results.append((pkg, bin))
    
    # Verify first package was assigned
    assert results[0][1] is not None
    
    # Verify oversized package was rejected
    assert results[1][1] is None
    
    # Verify third package was still assigned successfully
    assert results[2][1] is not None
    
    # Verify database only has logs for successful assignments
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM ShipmentLogs WHERE operation_type = 'bin_assignment'")
    count = cursor.fetchone()['count']
    
    assert count == 2, "Should only have 2 bin assignment logs (oversized package rejected)"
    
    conn.close()



def test_complete_loading_flow(reset_singleton, temp_db):
    """
    Integration test: Complete truck loading flow with backtracking algorithm.
    
    Tests the end-to-end workflow:
    1. Packages → Backtracking algorithm
    2. Backtracking → Truck load
    3. Truck load → Database log
    
    Validates: Requirements 4.1, 4.2, 4.5
    """
    # Initialize LogiMaster
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create a truck with limited capacity
    truck = Truck("TRUCK-001", 200.0)
    
    # Verify truck is empty initially
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0
    
    # Create packages to load
    packages = [
        Package.create(50.0, "New York"),
        Package.create(60.0, "Boston"),
        Package.create(40.0, "Chicago"),
        Package.create(70.0, "Seattle"),
        Package.create(30.0, "Miami"),
    ]
    
    # Step 1 & 2: Use backtracking algorithm to load truck optimally
    loaded_packages = master.load_truck(truck, packages)
    
    # Verify packages were loaded
    assert len(loaded_packages) > 0
    
    # Verify truck capacity constraint is respected
    total_load = sum(pkg.size for pkg in loaded_packages)
    assert total_load <= truck.max_capacity
    assert truck.current_load == total_load
    
    # Verify truck contains the loaded packages
    assert len(truck.packages) == len(loaded_packages)
    for pkg in loaded_packages:
        assert pkg in truck.packages
    
    # Verify loading stack is updated
    assert len(master.loading_stack) == len(loaded_packages)
    for i, pkg in enumerate(loaded_packages):
        assert master.loading_stack[i] is pkg
    
    # Step 3: Verify database logging for all loaded packages
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    for pkg in loaded_packages:
        # Query database for this package's loading log
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ? AND operation_type = 'truck_loading'
        """, (pkg.tracking_id,))
        
        log_entry = cursor.fetchone()
        
        # Verify log entry exists
        assert log_entry is not None, f"Log entry should exist for package {pkg.tracking_id}"
        
        # Verify log entry details
        assert log_entry['tracking_id'] == pkg.tracking_id
        assert log_entry['truck_id'] == truck.truck_id
        assert log_entry['status'] == 'loaded'
        assert log_entry['operation_type'] == 'truck_loading'
        assert log_entry['timestamp'] is not None
    
    conn.close()
    
    # Verify consistency between loading stack and truck state
    assert len(master.loading_stack) == len(truck.packages)
    for pkg in master.loading_stack:
        assert pkg in truck.packages


def test_complete_loading_flow_with_capacity_constraints(reset_singleton, temp_db):
    """
    Integration test: Truck loading with tight capacity constraints.
    
    Validates that backtracking algorithm respects capacity limits and
    finds optimal package combinations.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create a truck with limited capacity
    truck = Truck("TRUCK-002", 100.0)
    
    # Create packages where not all can fit
    packages = [
        Package.create(40.0, "City-A"),
        Package.create(35.0, "City-B"),
        Package.create(30.0, "City-C"),
        Package.create(25.0, "City-D"),
        Package.create(20.0, "City-E"),
    ]
    
    # Load truck
    loaded_packages = master.load_truck(truck, packages)
    
    # Verify capacity constraint is respected
    total_load = sum(pkg.size for pkg in loaded_packages)
    assert total_load <= truck.max_capacity
    assert truck.current_load == total_load
    
    # Verify at least some packages were loaded
    assert len(loaded_packages) > 0
    
    # Verify all loaded packages have database logs
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE truck_id = ? AND operation_type = 'truck_loading'
    """, (truck.truck_id,))
    
    count = cursor.fetchone()['count']
    assert count == len(loaded_packages)
    
    conn.close()


def test_complete_loading_flow_with_fragile_bundles(reset_singleton, temp_db):
    """
    Integration test: Truck loading with fragile bundle constraints.
    
    Validates that fragile bundles are loaded atomically (all or nothing).
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create a truck
    truck = Truck("TRUCK-003", 150.0)
    
    # Create packages with a fragile bundle
    packages = [
        Package.create(30.0, "City-A", fragile_bundle_id="BUNDLE-1"),
        Package.create(25.0, "City-B", fragile_bundle_id="BUNDLE-1"),
        Package.create(20.0, "City-C", fragile_bundle_id="BUNDLE-1"),
        Package.create(40.0, "City-D"),  # Regular package
        Package.create(35.0, "City-E"),  # Regular package
    ]
    
    # Load truck
    loaded_packages = master.load_truck(truck, packages)
    
    # Check if fragile bundle was loaded
    bundle_packages = [pkg for pkg in loaded_packages if pkg.fragile_bundle_id == "BUNDLE-1"]
    
    # Fragile bundle should be all-or-nothing
    if len(bundle_packages) > 0:
        # If any bundle package is loaded, all should be loaded
        assert len(bundle_packages) == 3, "All fragile bundle packages should be loaded together"
    
    # Verify capacity constraint
    total_load = sum(pkg.size for pkg in loaded_packages)
    assert total_load <= truck.max_capacity
    
    # Verify database logging
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    for pkg in loaded_packages:
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ? AND operation_type = 'truck_loading'
        """, (pkg.tracking_id,))
        
        log_entry = cursor.fetchone()
        assert log_entry is not None
    
    conn.close()


def test_complete_loading_flow_empty_package_list(reset_singleton, temp_db):
    """
    Integration test: Truck loading with empty package list.
    
    Validates that the system handles edge case of no packages to load.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-004", 200.0)
    
    # Load truck with empty package list
    loaded_packages = master.load_truck(truck, [])
    
    # Verify no packages were loaded
    assert len(loaded_packages) == 0
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0
    assert len(master.loading_stack) == 0
    
    # Verify no database logs were created
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE truck_id = ? AND operation_type = 'truck_loading'
    """, (truck.truck_id,))
    
    count = cursor.fetchone()['count']
    assert count == 0
    
    conn.close()


def test_complete_loading_flow_multiple_trucks(reset_singleton, temp_db):
    """
    Integration test: Loading multiple trucks sequentially.
    
    Validates that the system can handle multiple truck loading operations
    with proper state management.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create two trucks
    truck1 = Truck("TRUCK-005", 100.0)
    truck2 = Truck("TRUCK-006", 150.0)
    
    # Create packages for first truck
    packages1 = [
        Package.create(40.0, "City-A"),
        Package.create(50.0, "City-B"),
    ]
    
    # Load first truck
    loaded1 = master.load_truck(truck1, packages1)
    assert len(loaded1) > 0
    
    # Create packages for second truck
    packages2 = [
        Package.create(60.0, "City-C"),
        Package.create(70.0, "City-D"),
    ]
    
    # Load second truck
    loaded2 = master.load_truck(truck2, packages2)
    assert len(loaded2) > 0
    
    # Verify loading stack contains packages from both trucks
    assert len(master.loading_stack) == len(loaded1) + len(loaded2)
    
    # Verify database has logs for both trucks
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE truck_id = ? AND operation_type = 'truck_loading'
    """, (truck1.truck_id,))
    count1 = cursor.fetchone()['count']
    assert count1 == len(loaded1)
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE truck_id = ? AND operation_type = 'truck_loading'
    """, (truck2.truck_id,))
    count2 = cursor.fetchone()['count']
    assert count2 == len(loaded2)
    
    conn.close()



def test_complete_rollback_flow(reset_singleton, temp_db):
    """
    Integration test: Complete rollback flow with state consistency verification.
    
    Tests the end-to-end workflow:
    1. Load packages onto truck
    2. Rollback N packages
    3. Verify state consistency
    4. Verify database log
    
    Validates: Requirements 5.1, 5.2, 5.3, 5.4
    """
    # Initialize LogiMaster
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Create a truck
    truck = Truck("TRUCK-007", 300.0)
    
    # Create packages to load
    packages = [
        Package.create(50.0, "New York"),
        Package.create(60.0, "Boston"),
        Package.create(40.0, "Chicago"),
        Package.create(70.0, "Seattle"),
    ]
    
    # Step 1: Load packages onto truck
    loaded_packages = master.load_truck(truck, packages)
    
    # Verify packages were loaded
    assert len(loaded_packages) == 4
    initial_load = truck.current_load
    initial_stack_size = len(master.loading_stack)
    
    # Step 2: Rollback last 2 packages
    n = 2
    removed_packages = master.rollback_load(truck, n)
    
    # Verify correct number of packages were removed
    assert len(removed_packages) == n
    
    # Step 3: Verify state consistency
    
    # Verify loading stack was updated correctly (LIFO order)
    assert len(master.loading_stack) == initial_stack_size - n
    
    # Verify truck state was updated
    expected_load = initial_load - sum(pkg.size for pkg in removed_packages)
    assert truck.current_load == expected_load
    assert len(truck.packages) == len(loaded_packages) - n
    
    # Verify removed packages are no longer in truck
    for pkg in removed_packages:
        assert pkg not in truck.packages
    
    # Verify remaining packages are still in truck
    remaining_packages = loaded_packages[:-n]
    for pkg in remaining_packages:
        assert pkg in truck.packages
    
    # Verify LIFO order: removed packages should be the last ones loaded
    expected_removed = [loaded_packages[-1], loaded_packages[-2]]
    assert removed_packages == expected_removed
    
    # Verify consistency between loading stack and truck
    assert len(master.loading_stack) == len(truck.packages)
    for pkg in master.loading_stack:
        assert pkg in truck.packages
    
    # Step 4: Verify database logging for rollback
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    for pkg in removed_packages:
        # Query database for rollback log
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ? AND operation_type = 'rollback'
        """, (pkg.tracking_id,))
        
        log_entry = cursor.fetchone()
        
        # Verify log entry exists
        assert log_entry is not None, f"Rollback log should exist for package {pkg.tracking_id}"
        
        # Verify log entry details
        assert log_entry['tracking_id'] == pkg.tracking_id
        assert log_entry['status'] == 'rolled_back'
        assert log_entry['operation_type'] == 'rollback'
        assert log_entry['timestamp'] is not None
    
    conn.close()


def test_rollback_flow_complete_unload(reset_singleton, temp_db):
    """
    Integration test: Rollback all packages from truck.
    
    Validates that rolling back all packages returns truck to empty state.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-008", 200.0)
    
    packages = [
        Package.create(40.0, "City-A"),
        Package.create(50.0, "City-B"),
        Package.create(30.0, "City-C"),
    ]
    
    # Load packages
    loaded_packages = master.load_truck(truck, packages)
    assert len(loaded_packages) == 3
    
    # Rollback all packages
    removed_packages = master.rollback_load(truck, len(loaded_packages))
    
    # Verify all packages were removed
    assert len(removed_packages) == len(loaded_packages)
    
    # Verify truck is empty
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0
    
    # Verify loading stack is empty
    assert len(master.loading_stack) == 0
    
    # Verify database has rollback logs for all packages
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE operation_type = 'rollback'
    """)
    count = cursor.fetchone()['count']
    assert count == len(loaded_packages)
    
    conn.close()


def test_rollback_flow_partial_then_reload(reset_singleton, temp_db):
    """
    Integration test: Rollback some packages then load new ones.
    
    Validates that the system can handle rollback followed by new loading operations.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-009", 250.0)
    
    # First load
    packages1 = [
        Package.create(50.0, "City-A"),
        Package.create(60.0, "City-B"),
        Package.create(40.0, "City-C"),
    ]
    
    loaded1 = master.load_truck(truck, packages1)
    assert len(loaded1) == 3
    
    # Rollback 1 package
    removed = master.rollback_load(truck, 1)
    assert len(removed) == 1
    
    # Verify state after rollback
    assert len(master.loading_stack) == 2
    assert len(truck.packages) == 2
    
    # Load more packages
    packages2 = [
        Package.create(70.0, "City-D"),
        Package.create(30.0, "City-E"),
    ]
    
    loaded2 = master.load_truck(truck, packages2)
    assert len(loaded2) > 0
    
    # Verify final state
    total_in_stack = len(master.loading_stack)
    assert total_in_stack == 2 + len(loaded2)
    assert len(truck.packages) == total_in_stack
    
    # Verify consistency
    for pkg in master.loading_stack:
        assert pkg in truck.packages


def test_rollback_flow_exceeds_stack_size(reset_singleton, temp_db):
    """
    Integration test: Rollback with N greater than stack size.
    
    Validates that rollback handles edge case where N > number of loaded packages.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-010", 200.0)
    
    packages = [
        Package.create(50.0, "City-A"),
        Package.create(60.0, "City-B"),
    ]
    
    # Load packages
    loaded_packages = master.load_truck(truck, packages)
    assert len(loaded_packages) == 2
    
    # Try to rollback more packages than loaded
    removed_packages = master.rollback_load(truck, 10)
    
    # Should only remove the packages that were loaded
    assert len(removed_packages) == len(loaded_packages)
    
    # Verify truck is empty
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0
    assert len(master.loading_stack) == 0


def test_rollback_flow_empty_stack(reset_singleton, temp_db):
    """
    Integration test: Rollback on empty loading stack.
    
    Validates that rollback handles edge case of empty stack gracefully.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-011", 200.0)
    
    # Verify stack is empty
    assert len(master.loading_stack) == 0
    
    # Try to rollback from empty stack
    removed_packages = master.rollback_load(truck, 5)
    
    # Should return empty list
    assert len(removed_packages) == 0
    
    # Verify truck remains empty
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0


def test_rollback_flow_with_multiple_operations(reset_singleton, temp_db):
    """
    Integration test: Multiple rollback operations in sequence.
    
    Validates that multiple rollback operations maintain consistency.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    truck = Truck("TRUCK-012", 300.0)
    
    packages = [
        Package.create(40.0, "City-A"),
        Package.create(50.0, "City-B"),
        Package.create(30.0, "City-C"),
        Package.create(60.0, "City-D"),
        Package.create(45.0, "City-E"),
    ]
    
    # Load all packages
    loaded_packages = master.load_truck(truck, packages)
    assert len(loaded_packages) == 5
    
    # First rollback: remove 2 packages
    removed1 = master.rollback_load(truck, 2)
    assert len(removed1) == 2
    assert len(master.loading_stack) == 3
    
    # Second rollback: remove 1 package
    removed2 = master.rollback_load(truck, 1)
    assert len(removed2) == 1
    assert len(master.loading_stack) == 2
    
    # Third rollback: remove 2 packages (should only remove remaining 2)
    removed3 = master.rollback_load(truck, 2)
    assert len(removed3) == 2
    assert len(master.loading_stack) == 0
    
    # Verify truck is empty
    assert truck.current_load == 0.0
    assert len(truck.packages) == 0
    
    # Verify all rollbacks were logged
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT COUNT(*) as count FROM ShipmentLogs 
        WHERE operation_type = 'rollback'
    """)
    count = cursor.fetchone()['count']
    assert count == 5  # All 5 packages should have rollback logs
    
    conn.close()


def test_complete_workflow_integration(reset_singleton, temp_db):
    """
    Integration test: Complete workflow combining all operations.
    
    Tests package arrival → queue → bin assignment → truck loading → rollback.
    Validates the entire system working together.
    """
    master = LogiMaster.get_instance()
    master.initialize(temp_db)
    
    # Step 1: Package arrival and queue processing
    packages = [
        Package.create(20.0, "New York"),
        Package.create(45.0, "Boston"),
        Package.create(30.0, "Chicago"),
    ]
    
    for pkg in packages:
        master.enqueue_package(pkg)
    
    # Process packages and assign to bins
    assigned_packages = []
    while len(master.conveyor_queue) > 0:
        pkg = master.process_next_package()
        bin = master.assign_bin(pkg)
        if bin is not None:
            assigned_packages.append(pkg)
    
    assert len(assigned_packages) == 3
    
    # Step 2: Load packages onto truck
    truck = Truck("TRUCK-013", 200.0)
    loaded_packages = master.load_truck(truck, assigned_packages)
    
    assert len(loaded_packages) == 3
    
    # Step 3: Rollback some packages
    removed_packages = master.rollback_load(truck, 1)
    
    assert len(removed_packages) == 1
    assert len(master.loading_stack) == 2
    
    # Verify complete database history
    conn = sqlite3.connect(temp_db)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Each package should have bin assignment and truck loading logs
    for pkg in loaded_packages:
        cursor.execute("""
            SELECT COUNT(*) as count FROM ShipmentLogs 
            WHERE tracking_id = ?
        """, (pkg.tracking_id,))
        
        count = cursor.fetchone()['count']
        
        if pkg in removed_packages:
            # Rolled back package should have 3 logs: bin assignment, truck loading, rollback
            assert count == 3
        else:
            # Other packages should have 2 logs: bin assignment, truck loading
            assert count == 2
    
    conn.close()
