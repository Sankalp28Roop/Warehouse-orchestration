"""
Property-based tests for DatabaseManager.
Uses Hypothesis to verify correctness properties across many inputs.
"""

import sqlite3
import pytest
from datetime import datetime
from hypothesis import given, strategies as st, settings
from database.manager import DatabaseManager
from database.schema import DatabaseSchema


# Feature: warehouse-orchestration, Property 15: Database error handling consistency
@settings(max_examples=100)
@given(
    tracking_id=st.text(min_size=1, max_size=50),
    bin_id=st.text(min_size=1, max_size=50),
    status=st.text(min_size=1, max_size=50)
)
def test_property_database_error_consistency(tracking_id, bin_id, status):
    """
    Property 15: Database error handling consistency
    
    For any database operation that fails with an exception, the system state
    (bin inventory, loading stack, truck state) should remain unchanged from
    before the operation.
    
    Validates: Requirements 6.4
    """
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Get initial state - count of log entries
    cursor = db_manager.connection.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM ShipmentLogs")
    initial_count = cursor.fetchone()['count']
    
    # Force a database error by closing the connection
    db_manager.connection.close()
    db_manager.connection = None
    
    # Try to perform an operation that should fail
    try:
        db_manager.log_bin_assignment(tracking_id, bin_id, datetime.now(), status)
    except RuntimeError:
        # Expected error - connection not established
        pass
    
    # Reconnect and verify state is unchanged
    db_manager.connect()
    cursor = db_manager.connection.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM ShipmentLogs")
    final_count = cursor.fetchone()['count']
    
    # State should be unchanged - no new log entries
    assert final_count == initial_count
    
    db_manager.close()


# Feature: warehouse-orchestration, Property 19: Primary key constraint enforcement
@settings(max_examples=100)
@given(
    bin_id=st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
    capacity1=st.floats(min_value=1.0, max_value=1000.0, allow_nan=False, allow_infinity=False),
    capacity2=st.floats(min_value=1.0, max_value=1000.0, allow_nan=False, allow_infinity=False),
    location1=st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
    location2=st.text(min_size=1, max_size=10, alphabet=st.characters(min_codepoint=65, max_codepoint=90))
)
def test_property_primary_key_enforcement(bin_id, capacity1, capacity2, location1, location2):
    """
    Property 19: Primary key constraint enforcement
    
    For any attempt to insert a duplicate primary key into BinConfiguration
    or ShipmentLogs tables, the database should reject the operation with a
    constraint violation error.
    
    Validates: Requirements 9.3
    """
    db_manager = DatabaseManager()
    db_manager.connect()
    
    cursor = db_manager.connection.cursor()
    
    # Insert first bin with this ID
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES (?, ?, ?, 'available')
    """, (bin_id, capacity1, location1))
    db_manager.connection.commit()
    
    # Try to insert duplicate primary key - should fail
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
            VALUES (?, ?, ?, 'available')
        """, (bin_id, capacity2, location2))
        db_manager.connection.commit()
    
    db_manager.close()


# Feature: warehouse-orchestration, Property 20: Foreign key constraint enforcement
@settings(max_examples=100)
@given(
    tracking_id=st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
    nonexistent_bin_id=st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
    status=st.sampled_from(['assigned', 'loaded', 'rolled_back'])
)
def test_property_foreign_key_enforcement(tracking_id, nonexistent_bin_id, status):
    """
    Property 20: Foreign key constraint enforcement
    
    For any attempt to insert a ShipmentLog record with a bin_id that doesn't
    exist in BinConfiguration, the database should reject the operation with a
    foreign key violation error.
    
    Validates: Requirements 9.4
    """
    db_manager = DatabaseManager()
    db_manager.connect()
    
    cursor = db_manager.connection.cursor()
    
    # Ensure foreign keys are enabled
    cursor.execute("PRAGMA foreign_keys = ON")
    
    # Verify the bin_id doesn't exist
    cursor.execute("SELECT COUNT(*) as count FROM BinConfiguration WHERE bin_id = ?", (nonexistent_bin_id,))
    count = cursor.fetchone()['count']
    
    if count == 0:
        # Try to insert shipment log with non-existent bin_id - should fail
        with pytest.raises(sqlite3.IntegrityError):
            cursor.execute("""
                INSERT INTO ShipmentLogs 
                (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
                VALUES (?, ?, NULL, ?, ?, 'bin_assignment')
            """, (tracking_id, nonexistent_bin_id, datetime.now(), status))
            db_manager.connection.commit()
    
    db_manager.close()



# Feature: warehouse-orchestration, Property 18: Tracking ID consistency across logs
@settings(max_examples=100)
@given(
    tracking_id=st.text(min_size=1, max_size=50, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
    operations=st.lists(
        st.tuples(
            st.sampled_from(['bin_assignment', 'truck_loading', 'rollback']),  # operation_type
            st.one_of(
                st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
                st.none()
            ),  # bin_id
            st.one_of(
                st.text(min_size=1, max_size=20, alphabet=st.characters(min_codepoint=65, max_codepoint=90)),
                st.none()
            ),  # truck_id
            st.sampled_from(['assigned', 'loaded', 'rolled_back', 'pending'])  # status
        ),
        min_size=1,
        max_size=10
    )
)
def test_property_tracking_id_consistency(tracking_id, operations):
    """
    Property 18: Tracking ID consistency across logs
    
    For any package with multiple database log entries, all entries should use
    the identical tracking ID value.
    
    Validates: Requirements 8.3, 8.4
    """
    db_manager = DatabaseManager()
    db_manager.connect()
    
    cursor = db_manager.connection.cursor()
    
    # Insert a bin for foreign key constraint (if needed)
    cursor.execute("""
        INSERT OR IGNORE INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('TEST-BIN-001', 100.0, 'A1', 'available')
    """)
    db_manager.connection.commit()
    
    # Insert multiple log entries for the same tracking ID
    for operation_type, bin_id, truck_id, status in operations:
        # Adjust bin_id/truck_id based on operation type to maintain consistency
        if operation_type == 'bin_assignment':
            # Use the test bin for bin assignments
            bin_id = 'TEST-BIN-001'
            truck_id = None
        elif operation_type == 'truck_loading':
            bin_id = None
            # truck_id can be any value
        elif operation_type == 'rollback':
            bin_id = None
            truck_id = None
        
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (tracking_id, bin_id, truck_id, datetime.now(), status, operation_type))
    
    db_manager.connection.commit()
    
    # Query all log entries for this tracking ID using the query_package_history method
    history = db_manager.query_package_history(tracking_id)
    
    # Verify all entries have the same tracking ID
    assert len(history) == len(operations), \
        f"Should have {len(operations)} log entries, got {len(history)}"
    
    for entry in history:
        assert entry['tracking_id'] == tracking_id, \
            f"All log entries should have tracking_id '{tracking_id}', found '{entry['tracking_id']}'"
    
    # Verify no entries have a different tracking ID
    cursor.execute("""
        SELECT DISTINCT tracking_id FROM ShipmentLogs
        WHERE tracking_id != ?
    """, (tracking_id,))
    
    other_tracking_ids = cursor.fetchall()
    
    # If there are other tracking IDs in the database, verify they don't appear in our history
    for row in other_tracking_ids:
        other_id = row['tracking_id']
        assert all(entry['tracking_id'] != other_id for entry in history), \
            f"History should not contain entries with tracking_id '{other_id}'"
    
    db_manager.close()
