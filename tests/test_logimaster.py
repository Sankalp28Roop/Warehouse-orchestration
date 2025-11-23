"""
Tests for LogiMaster singleton controller.
Tests singleton pattern, initialization, and queue operations.
"""

import pytest
import sqlite3
from logimaster import LogiMaster
from models import Package, StorageBin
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
        ('BIN-003', 25.0, 'B1', 'available'),
        ('BIN-004', 75.0, 'B2', 'occupied'),
    ]
    cursor.executemany(
        "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
        bins
    )
    conn.commit()
    conn.close()
    
    return str(db_path)


def test_singleton_instance_uniqueness(reset_singleton):
    """Unit test: Verify singleton pattern returns same instance."""
    instance1 = LogiMaster.get_instance()
    instance2 = LogiMaster.get_instance()
    
    assert instance1 is instance2, "get_instance() should return the same object"


def test_singleton_multiple_calls(reset_singleton):
    """Unit test: Verify multiple get_instance calls return same instance."""
    instances = [LogiMaster.get_instance() for _ in range(10)]
    
    # All instances should be the same object
    assert all(inst is instances[0] for inst in instances), \
        "All get_instance() calls should return the same singleton instance"


def test_direct_instantiation_raises_error(reset_singleton):
    """Unit test: Verify direct instantiation is prevented after singleton exists."""
    _ = LogiMaster.get_instance()
    
    with pytest.raises(RuntimeError, match="Use get_instance"):
        LogiMaster()


def test_initialization_establishes_connection(reset_singleton, db_with_bins):
    """Unit test: Verify initialize establishes database connection."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    assert master.db_connection is not None
    assert master.db_connection.connection is not None


def test_initialization_loads_bins(reset_singleton, db_with_bins):
    """Unit test: Verify initialize loads bin configuration from database."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    assert len(master.bin_inventory) == 4
    assert all(isinstance(bin, StorageBin) for bin in master.bin_inventory)


def test_bins_sorted_by_capacity(reset_singleton, db_with_bins):
    """Unit test: Verify bins are sorted by capacity after initialization."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    capacities = [bin.capacity for bin in master.bin_inventory]
    assert capacities == sorted(capacities), "Bins should be sorted by capacity"


def test_bin_occupied_status_loaded(reset_singleton, db_with_bins):
    """Unit test: Verify occupied status is loaded from database."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Find the bin that should be occupied (BIN-004 with capacity 75.0)
    occupied_bins = [bin for bin in master.bin_inventory if bin.occupied]
    assert len(occupied_bins) == 1
    assert occupied_bins[0].bin_id == 'BIN-004'


def test_enqueue_package(reset_singleton):
    """Unit test: Verify package can be added to conveyor queue."""
    master = LogiMaster.get_instance()
    pkg = Package.create(10.0, "New York")
    
    master.enqueue_package(pkg)
    
    assert len(master.conveyor_queue) == 1
    assert master.conveyor_queue[0] is pkg


def test_enqueue_multiple_packages(reset_singleton):
    """Unit test: Verify multiple packages can be enqueued."""
    master = LogiMaster.get_instance()
    packages = [Package.create(i * 10.0, f"City-{i}") for i in range(5)]
    
    for pkg in packages:
        master.enqueue_package(pkg)
    
    assert len(master.conveyor_queue) == 5


def test_process_next_package_fifo(reset_singleton):
    """Unit test: Verify packages are processed in FIFO order."""
    master = LogiMaster.get_instance()
    packages = [Package.create(i * 10.0, f"City-{i}") for i in range(3)]
    
    for pkg in packages:
        master.enqueue_package(pkg)
    
    # Process packages and verify FIFO order
    processed = []
    while True:
        pkg = master.process_next_package()
        if pkg is None:
            break
        processed.append(pkg)
    
    assert processed == packages, "Packages should be processed in FIFO order"


def test_process_next_package_empty_queue(reset_singleton):
    """Unit test: Verify processing empty queue returns None."""
    master = LogiMaster.get_instance()
    
    result = master.process_next_package()
    
    assert result is None


def test_queue_operations_maintain_order(reset_singleton):
    """Unit test: Verify enqueue and process maintain FIFO order."""
    master = LogiMaster.get_instance()
    
    pkg1 = Package.create(10.0, "City-1")
    pkg2 = Package.create(20.0, "City-2")
    pkg3 = Package.create(30.0, "City-3")
    
    master.enqueue_package(pkg1)
    master.enqueue_package(pkg2)
    
    first = master.process_next_package()
    assert first is pkg1
    
    master.enqueue_package(pkg3)
    
    second = master.process_next_package()
    third = master.process_next_package()
    
    assert second is pkg2
    assert third is pkg3


def test_loading_stack_initialized_empty(reset_singleton):
    """Unit test: Verify loading stack is initialized as empty list."""
    master = LogiMaster.get_instance()
    
    assert isinstance(master.loading_stack, list)
    assert len(master.loading_stack) == 0


def test_binary_search_best_fit_finds_smallest_bin(reset_singleton, db_with_bins):
    """Unit test: Verify binary search finds smallest suitable bin."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Package size 30 should fit in bin with capacity 50 (smallest available >= 30)
    bin = master.binary_search_best_fit(30.0)
    
    assert bin is not None
    assert bin.capacity == 50.0


def test_binary_search_best_fit_exact_match(reset_singleton, db_with_bins):
    """Unit test: Verify binary search finds exact capacity match."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Package size 25 should fit in bin with capacity 25
    bin = master.binary_search_best_fit(25.0)
    
    assert bin is not None
    assert bin.capacity == 25.0


def test_binary_search_best_fit_no_suitable_bin(reset_singleton, db_with_bins):
    """Unit test: Verify binary search returns None when no bin fits."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Package size 150 is larger than all available bins
    bin = master.binary_search_best_fit(150.0)
    
    assert bin is None


def test_binary_search_skips_occupied_bins(reset_singleton, db_with_bins):
    """Unit test: Verify binary search skips occupied bins."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Package size 70 would fit in bin with capacity 75, but it's occupied
    # Should find bin with capacity 100 instead
    bin = master.binary_search_best_fit(70.0)
    
    assert bin is not None
    assert bin.capacity == 100.0
    assert not bin.occupied


def test_assign_bin_success(reset_singleton, db_with_bins):
    """Unit test: Verify assign_bin successfully assigns package to bin."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    pkg = Package.create(30.0, "New York")
    bin = master.assign_bin(pkg)
    
    assert bin is not None
    assert bin.occupied
    assert bin.current_package is pkg


def test_assign_bin_marks_bin_occupied(reset_singleton, db_with_bins):
    """Unit test: Verify assign_bin marks bin as occupied."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    pkg = Package.create(20.0, "Boston")
    bin = master.assign_bin(pkg)
    
    assert bin.occupied is True
    assert bin.get_available_capacity() == 0.0


def test_assign_bin_logs_to_database(reset_singleton, db_with_bins):
    """Unit test: Verify assign_bin logs assignment to database."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    pkg = Package.create(30.0, "Chicago")
    bin = master.assign_bin(pkg)
    
    # Query database to verify log entry
    cursor = master.db_connection.connection.cursor()
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE tracking_id = ? AND bin_id = ? AND operation_type = 'bin_assignment'
    """, (pkg.tracking_id, bin.bin_id))
    
    log_entry = cursor.fetchone()
    assert log_entry is not None
    assert log_entry['status'] == 'assigned'


def test_assign_bin_oversized_package(reset_singleton, db_with_bins):
    """Unit test: Verify assign_bin returns None for oversized package."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    pkg = Package.create(200.0, "Los Angeles")
    bin = master.assign_bin(pkg)
    
    assert bin is None


def test_assign_bin_no_bins_modified_on_failure(reset_singleton, db_with_bins):
    """Unit test: Verify no bins are modified when assignment fails."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Get initial state
    initial_occupied = [b.occupied for b in master.bin_inventory]
    
    pkg = Package.create(200.0, "Seattle")
    bin = master.assign_bin(pkg)
    
    assert bin is None
    # Verify no bins were modified
    final_occupied = [b.occupied for b in master.bin_inventory]
    assert initial_occupied == final_occupied


# Property-based tests

from hypothesis import given, strategies as st


# Feature: warehouse-orchestration, Property 1: Singleton instance uniqueness
# Validates: Requirements 1.1
@given(st.integers(min_value=1, max_value=100))
def test_property_singleton_uniqueness(num_calls):
    """
    Property 1: Singleton instance uniqueness
    For any sequence of calls to get_instance(), all returned references should point 
    to the same LogiMaster object.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        instances = [LogiMaster.get_instance() for _ in range(num_calls)]
        
        # All instances should be the exact same object (same id)
        first_id = id(instances[0])
        assert all(id(inst) == first_id for inst in instances), \
            "All get_instance() calls must return the same singleton instance"
    finally:
        # Clean up after test
        LogiMaster.reset_instance()



# Feature: warehouse-orchestration, Property 7: FIFO queue ordering
# Validates: Requirements 3.2, 3.3
@given(st.lists(
    st.tuples(
        st.floats(min_value=0.1, max_value=1000.0),
        st.text(min_size=1, max_size=50),
        st.one_of(st.none(), st.text(min_size=1, max_size=20))
    ),
    min_size=1,
    max_size=50
))
def test_property_fifo_queue_ordering(package_specs):
    """
    Property 7: FIFO queue ordering
    For any sequence of packages enqueued to the conveyor, dequeuing them should 
    produce the same sequence in the same order.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        master = LogiMaster.get_instance()
        
        # Create packages from specs
        packages = [Package.create(size, dest, bundle_id) 
                   for size, dest, bundle_id in package_specs]
        
        # Enqueue all packages
        for pkg in packages:
            master.enqueue_package(pkg)
        
        # Dequeue all packages
        dequeued = []
        while True:
            pkg = master.process_next_package()
            if pkg is None:
                break
            dequeued.append(pkg)
        
        # Verify FIFO order: dequeued should match original order
        assert len(dequeued) == len(packages), \
            "All enqueued packages should be dequeued"
        assert dequeued == packages, \
            "Packages should be dequeued in the same order they were enqueued (FIFO)"
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 3: Best-fit bin allocation
# Validates: Requirements 2.1
@given(
    st.lists(
        st.tuples(
            st.text(min_size=1, max_size=20),  # bin_id
            st.floats(min_value=10.0, max_value=500.0),  # capacity
            st.text(min_size=1, max_size=10),  # location_code
            st.booleans()  # occupied status
        ),
        min_size=1,
        max_size=20
    ),
    st.floats(min_value=1.0, max_value=500.0)  # package_size
)
def test_property_best_fit_allocation(bin_specs, package_size):
    """
    Property 3: Best-fit bin allocation
    For any package and available bin inventory, if a bin is assigned, it should be 
    the smallest bin with capacity greater than or equal to the package size.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        master = LogiMaster.get_instance()
        
        # Create bins from specs
        bins = []
        for i, (bin_id, capacity, location, occupied) in enumerate(bin_specs):
            # Ensure unique bin IDs
            unique_id = f"{bin_id}-{i}"
            bin = StorageBin(unique_id, capacity, location)
            bin.occupied = occupied
            bins.append(bin)
        
        # Sort bins by capacity (as required by binary search)
        bins.sort()
        master.bin_inventory = bins
        
        # Find the best-fit bin using binary search
        result_bin = master.binary_search_best_fit(package_size)
        
        # Find all available bins that can fit the package
        available_bins = [b for b in bins if not b.occupied and b.capacity >= package_size]
        
        if not available_bins:
            # No suitable bin exists
            assert result_bin is None, \
                "Should return None when no available bin can fit the package"
        else:
            # A suitable bin exists - verify it's the smallest one
            assert result_bin is not None, \
                "Should return a bin when suitable bins exist"
            
            # The result should be the smallest available bin that fits
            smallest_suitable = min(available_bins, key=lambda b: b.capacity)
            assert result_bin.capacity == smallest_suitable.capacity, \
                f"Should return smallest bin that fits: expected capacity {smallest_suitable.capacity}, got {result_bin.capacity}"
            
            # Verify the result bin is available and can fit the package
            assert not result_bin.occupied, \
                "Returned bin should not be occupied"
            assert result_bin.capacity >= package_size, \
                f"Returned bin capacity ({result_bin.capacity}) should be >= package size ({package_size})"
            
            # Verify no smaller available bin can fit the package
            for bin in bins:
                if not bin.occupied and bin.capacity < result_bin.capacity:
                    assert bin.capacity < package_size, \
                        f"No smaller available bin should be able to fit the package: bin {bin.bin_id} with capacity {bin.capacity} < {result_bin.capacity} but >= {package_size}"
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 4: Bin occupation after assignment
# Validates: Requirements 2.2
@given(
    st.lists(
        st.tuples(
            st.text(min_size=1, max_size=20),  # bin_id
            st.floats(min_value=10.0, max_value=500.0),  # capacity
            st.text(min_size=1, max_size=10),  # location_code
        ),
        min_size=1,
        max_size=20
    ),
    st.floats(min_value=1.0, max_value=500.0),  # package_size
    st.text(min_size=1, max_size=50)  # destination
)
def test_property_bin_occupation_after_assignment(bin_specs, package_size, destination):
    """
    Property 4: Bin occupation after assignment
    For any package successfully assigned to a bin, that bin should be marked as 
    occupied immediately after assignment.
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database for this test
        import tempfile
        import os
        import sqlite3
        from database.schema import DatabaseSchema
        
        # Create temp database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert bins into database
            cursor = conn.cursor()
            for i, (bin_id, capacity, location) in enumerate(bin_specs):
                unique_id = f"{bin_id}-{i}"
                cursor.execute(
                    "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                    (unique_id, capacity, location, 'available')
                )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster with database
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create a package
            pkg = Package.create(package_size, destination)
            
            # Attempt to assign the package to a bin
            assigned_bin = master.assign_bin(pkg)
            
            # If a bin was assigned, verify it's marked as occupied
            if assigned_bin is not None:
                assert assigned_bin.occupied is True, \
                    f"Bin {assigned_bin.bin_id} should be marked as occupied after assignment"
                
                # Verify the bin's available capacity is 0
                assert assigned_bin.get_available_capacity() == 0.0, \
                    f"Occupied bin should have 0 available capacity, got {assigned_bin.get_available_capacity()}"
                
                # Verify the package is stored in the bin
                assert assigned_bin.current_package is pkg, \
                    "Assigned bin should reference the package"
                
                # Verify the bin had sufficient capacity for the package
                assert assigned_bin.capacity >= package_size, \
                    f"Assigned bin capacity ({assigned_bin.capacity}) should be >= package size ({package_size})"
            else:
                # If no bin was assigned, verify no bins were modified
                # All bins should remain unoccupied
                for bin in master.bin_inventory:
                    assert bin.occupied is False, \
                        f"No bins should be occupied when assignment fails"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 6: Oversized package rejection
# Validates: Requirements 2.4
@given(
    st.lists(
        st.tuples(
            st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # bin_id
            st.floats(min_value=10.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # capacity
            st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # location_code
        ),
        min_size=1,
        max_size=20
    ),
    st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90))  # destination
)
def test_property_oversized_package_rejection(bin_specs, destination):
    """
    Property 6: Oversized package rejection
    
    For any package with size larger than all available bin capacities, the assignment 
    operation should return an error status and not modify any bin state.
    
    Validates: Requirements 2.4
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database for this test
        import tempfile
        import os
        import sqlite3
        from database.schema import DatabaseSchema
        
        # Create temp database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert bins into database
            cursor = conn.cursor()
            max_capacity = 0.0
            for i, (bin_id, capacity, location) in enumerate(bin_specs):
                unique_id = f"{bin_id}-{i}"
                cursor.execute(
                    "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                    (unique_id, capacity, location, 'available')
                )
                max_capacity = max(max_capacity, capacity)
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster with database
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Capture initial state of all bins
            initial_bin_states = [
                {
                    'bin_id': bin.bin_id,
                    'occupied': bin.occupied,
                    'current_package': bin.current_package,
                    'available_capacity': bin.get_available_capacity()
                }
                for bin in master.bin_inventory
            ]
            
            # Create a package that is larger than all available bins
            # Add a buffer to ensure it's definitely oversized
            oversized_package_size = max_capacity + 100.0
            pkg = Package.create(oversized_package_size, destination)
            
            # Attempt to assign the oversized package
            assigned_bin = master.assign_bin(pkg)
            
            # Verify assignment returns None (error status)
            assert assigned_bin is None, \
                f"Assignment should return None for oversized package (size {oversized_package_size} > max capacity {max_capacity})"
            
            # Verify no bins were modified
            for i, bin in enumerate(master.bin_inventory):
                initial_state = initial_bin_states[i]
                
                assert bin.occupied == initial_state['occupied'], \
                    f"Bin {bin.bin_id} occupation status should not change on failed assignment"
                
                assert bin.current_package == initial_state['current_package'], \
                    f"Bin {bin.bin_id} current_package should not change on failed assignment"
                
                assert bin.get_available_capacity() == initial_state['available_capacity'], \
                    f"Bin {bin.bin_id} available capacity should not change on failed assignment"
            
            # Verify no database log entry was created for the failed assignment
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT COUNT(*) as count FROM ShipmentLogs 
                WHERE tracking_id = ?
            """, (pkg.tracking_id,))
            
            count = cursor.fetchone()['count']
            
            assert count == 0, \
                f"No log entry should exist for rejected oversized package"
            
            conn.close()
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 2: Bin inventory sorted invariant
# Validates: Requirements 1.3
@given(
    st.lists(
        st.tuples(
            st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # bin_id
            st.floats(min_value=10.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # capacity
            st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # location_code
            st.sampled_from(['available', 'occupied', 'maintenance'])  # status
        ),
        min_size=1,
        max_size=50
    )
)
def test_property_bin_inventory_sorted_invariant(bin_specs):
    """
    Property 2: Bin inventory sorted invariant
    
    For any state of the LogiTech System after initialization, the bin inventory list 
    should be sorted in ascending order by capacity.
    
    Validates: Requirements 1.3
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database for this test
        import tempfile
        import os
        import sqlite3
        from database.schema import DatabaseSchema
        
        # Create temp database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert bins into database in random order
            cursor = conn.cursor()
            for i, (bin_id, capacity, location, status) in enumerate(bin_specs):
                unique_id = f"{bin_id}-{i}"
                cursor.execute(
                    "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                    (unique_id, capacity, location, status)
                )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster with database
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Verify bin inventory is sorted by capacity
            capacities = [bin.capacity for bin in master.bin_inventory]
            sorted_capacities = sorted(capacities)
            
            assert capacities == sorted_capacities, \
                f"Bin inventory should be sorted by capacity after initialization. Got {capacities}, expected {sorted_capacities}"
            
            # Verify the invariant holds: each bin's capacity should be <= the next bin's capacity
            for i in range(len(master.bin_inventory) - 1):
                current_bin = master.bin_inventory[i]
                next_bin = master.bin_inventory[i + 1]
                
                assert current_bin.capacity <= next_bin.capacity, \
                    f"Bin at index {i} (capacity {current_bin.capacity}) should have capacity <= bin at index {i+1} (capacity {next_bin.capacity})"
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


# Feature: warehouse-orchestration, Property 5: Database logging for bin assignments
# Validates: Requirements 2.3
@given(
    st.lists(
        st.tuples(
            st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # bin_id
            st.floats(min_value=10.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # capacity
            st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),  # location_code
        ),
        min_size=1,
        max_size=20
    ),
    st.floats(min_value=1.0, max_value=500.0, allow_nan=False, allow_infinity=False),  # package_size
    st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90))  # destination
)
def test_property_assignment_logging(bin_specs, package_size, destination):
    """
    Property 5: Database logging for bin assignments
    
    For any package assigned to a storage bin, the Shipment Log table should contain 
    a record with the package's tracking ID, bin ID, timestamp, and status.
    
    Validates: Requirements 2.3
    """
    # Reset singleton before test
    LogiMaster.reset_instance()
    
    try:
        # Create a temporary database for this test
        import tempfile
        import os
        import sqlite3
        from database.schema import DatabaseSchema
        
        # Create temp database
        fd, db_path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        
        try:
            # Initialize database schema
            conn = sqlite3.connect(db_path)
            DatabaseSchema.create_schema(conn)
            
            # Insert bins into database
            cursor = conn.cursor()
            for i, (bin_id, capacity, location) in enumerate(bin_specs):
                unique_id = f"{bin_id}-{i}"
                cursor.execute(
                    "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
                    (unique_id, capacity, location, 'available')
                )
            conn.commit()
            conn.close()
            
            # Initialize LogiMaster with database
            master = LogiMaster.get_instance()
            master.initialize(db_path)
            
            # Create a package
            pkg = Package.create(package_size, destination)
            
            # Attempt to assign the package to a bin
            assigned_bin = master.assign_bin(pkg)
            
            # If a bin was assigned, verify the database log entry exists
            if assigned_bin is not None:
                # Query database to verify log entry
                conn = sqlite3.connect(db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT * FROM ShipmentLogs 
                    WHERE tracking_id = ? AND bin_id = ? AND operation_type = 'bin_assignment'
                """, (pkg.tracking_id, assigned_bin.bin_id))
                
                log_entry = cursor.fetchone()
                
                # Verify log entry exists
                assert log_entry is not None, \
                    f"Database should contain log entry for package {pkg.tracking_id} assigned to bin {assigned_bin.bin_id}"
                
                # Verify log entry contains correct information
                assert log_entry['tracking_id'] == pkg.tracking_id, \
                    f"Log entry tracking_id should match package tracking_id"
                
                assert log_entry['bin_id'] == assigned_bin.bin_id, \
                    f"Log entry bin_id should match assigned bin_id"
                
                assert log_entry['status'] == 'assigned', \
                    f"Log entry status should be 'assigned', got '{log_entry['status']}'"
                
                assert log_entry['operation_type'] == 'bin_assignment', \
                    f"Log entry operation_type should be 'bin_assignment', got '{log_entry['operation_type']}'"
                
                # Verify timestamp exists and is not null
                assert log_entry['timestamp'] is not None, \
                    "Log entry should have a timestamp"
                
                conn.close()
            else:
                # If no bin was assigned, verify no log entry was created for this package
                conn = sqlite3.connect(db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT COUNT(*) as count FROM ShipmentLogs 
                    WHERE tracking_id = ?
                """, (pkg.tracking_id,))
                
                count = cursor.fetchone()['count']
                
                assert count == 0, \
                    f"No log entry should exist when assignment fails"
                
                conn.close()
        finally:
            # Clean up temp database
            if os.path.exists(db_path):
                os.unlink(db_path)
    finally:
        # Clean up after test
        LogiMaster.reset_instance()


def test_query_package_history_integration(reset_singleton, db_with_bins):
    """Integration test: Verify query_package_history returns complete package history."""
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Create and assign a package to a bin
    pkg = Package.create(30.0, "New York")
    bin = master.assign_bin(pkg)
    
    assert bin is not None, "Package should be assigned to a bin"
    
    # Query package history
    history = master.query_package_history(pkg.tracking_id)
    
    # Verify history contains the bin assignment
    assert len(history) >= 1
    assert history[0]['tracking_id'] == pkg.tracking_id
    assert history[0]['bin_id'] == bin.bin_id
    assert history[0]['operation_type'] == 'bin_assignment'
    assert history[0]['status'] == 'assigned'


def test_query_package_history_without_connection(reset_singleton):
    """Unit test: Verify query_package_history raises error without connection."""
    master = LogiMaster.get_instance()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        master.query_package_history('PKG-TEST')


def test_query_package_history_multiple_operations(reset_singleton, db_with_bins):
    """Integration test: Verify query_package_history returns all operations for a package."""
    from models import Truck
    
    master = LogiMaster.get_instance()
    master.initialize(db_with_bins)
    
    # Create a package and assign to bin
    pkg = Package.create(30.0, "Boston")
    bin = master.assign_bin(pkg)
    assert bin is not None
    
    # Load package onto a truck
    truck = Truck("TRUCK-001", 1000.0)
    loaded = master.load_truck(truck, [pkg])
    assert len(loaded) == 1
    
    # Query package history
    history = master.query_package_history(pkg.tracking_id)
    
    # Should have 2 entries: bin assignment and truck loading
    assert len(history) == 2
    
    # First entry should be bin assignment
    assert history[0]['operation_type'] == 'bin_assignment'
    assert history[0]['bin_id'] == bin.bin_id
    
    # Second entry should be truck loading
    assert history[1]['operation_type'] == 'truck_loading'
    assert history[1]['truck_id'] == truck.truck_id
    
    # All entries should have the same tracking ID
    assert all(entry['tracking_id'] == pkg.tracking_id for entry in history)
