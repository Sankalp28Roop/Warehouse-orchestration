"""
Tests for DatabaseManager class functionality.
Validates database operations, logging, and error handling.
"""

import sqlite3
import pytest
from datetime import datetime
from database.manager import DatabaseManager
from database.schema import DatabaseSchema


def test_database_manager_initialization():
    """Test DatabaseManager initialization with different paths."""
    # In-memory database
    db_manager = DatabaseManager()
    assert db_manager.db_path == ":memory:"
    assert db_manager.connection is None
    
    # File-based database
    db_manager_file = DatabaseManager("test.db")
    assert db_manager_file.db_path == "test.db"


def test_connect_and_close():
    """Test database connection and closure."""
    db_manager = DatabaseManager()
    
    # Connect
    conn = db_manager.connect()
    assert conn is not None
    assert db_manager.connection is not None
    
    # Close
    db_manager.close()
    assert db_manager.connection is None


def test_load_bin_configuration():
    """Test loading bin configuration from database."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Insert test data
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN002', 100.0, 'B2', 'occupied')
    """)
    db_manager.connection.commit()
    
    # Load configuration
    bins = db_manager.load_bin_configuration()
    
    assert len(bins) == 2
    assert bins[0]['bin_id'] == 'BIN001'
    assert bins[0]['capacity'] == 50.0
    assert bins[0]['location_code'] == 'A1'
    assert bins[0]['status'] == 'available'
    
    assert bins[1]['bin_id'] == 'BIN002'
    assert bins[1]['capacity'] == 100.0
    
    db_manager.close()


def test_load_bin_configuration_without_connection():
    """Test that load_bin_configuration raises error without connection."""
    db_manager = DatabaseManager()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        db_manager.load_bin_configuration()


def test_log_bin_assignment():
    """Test logging package assignment to storage bin."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Insert a bin first
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    db_manager.connection.commit()
    
    # Log assignment
    timestamp = datetime.now()
    db_manager.log_bin_assignment('PKG001', 'BIN001', timestamp, 'assigned')
    
    # Verify log entry
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE tracking_id = 'PKG001' AND operation_type = 'bin_assignment'
    """)
    row = cursor.fetchone()
    
    assert row is not None
    assert row['tracking_id'] == 'PKG001'
    assert row['bin_id'] == 'BIN001'
    assert row['truck_id'] is None
    assert row['status'] == 'assigned'
    assert row['operation_type'] == 'bin_assignment'
    
    db_manager.close()


def test_log_bin_assignment_without_connection():
    """Test that log_bin_assignment raises error without connection."""
    db_manager = DatabaseManager()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        db_manager.log_bin_assignment('PKG001', 'BIN001', datetime.now(), 'assigned')


def test_log_truck_loading():
    """Test logging package loading onto truck."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Log truck loading
    timestamp = datetime.now()
    db_manager.log_truck_loading('PKG002', 'TRUCK001', timestamp, 'loaded')
    
    # Verify log entry
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE tracking_id = 'PKG002' AND operation_type = 'truck_loading'
    """)
    row = cursor.fetchone()
    
    assert row is not None
    assert row['tracking_id'] == 'PKG002'
    assert row['bin_id'] is None
    assert row['truck_id'] == 'TRUCK001'
    assert row['status'] == 'loaded'
    assert row['operation_type'] == 'truck_loading'
    
    db_manager.close()


def test_log_truck_loading_without_connection():
    """Test that log_truck_loading raises error without connection."""
    db_manager = DatabaseManager()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        db_manager.log_truck_loading('PKG002', 'TRUCK001', datetime.now(), 'loaded')


def test_log_rollback():
    """Test logging rollback operation."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Log rollback
    timestamp = datetime.now()
    db_manager.log_rollback('PKG003', timestamp, 'rolled_back')
    
    # Verify log entry
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE tracking_id = 'PKG003' AND operation_type = 'rollback'
    """)
    row = cursor.fetchone()
    
    assert row is not None
    assert row['tracking_id'] == 'PKG003'
    assert row['bin_id'] is None
    assert row['truck_id'] is None
    assert row['status'] == 'rolled_back'
    assert row['operation_type'] == 'rollback'
    
    db_manager.close()


def test_log_rollback_without_connection():
    """Test that log_rollback raises error without connection."""
    db_manager = DatabaseManager()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        db_manager.log_rollback('PKG003', datetime.now(), 'rolled_back')


def test_execute_with_retry_success():
    """Test execute_with_retry with successful operation."""
    db_manager = DatabaseManager()
    
    call_count = 0
    
    def successful_operation():
        nonlocal call_count
        call_count += 1
        return "success"
    
    result = db_manager.execute_with_retry(successful_operation)
    
    assert result == "success"
    assert call_count == 1


def test_execute_with_retry_eventual_success():
    """Test execute_with_retry with operation that succeeds after failures."""
    db_manager = DatabaseManager()
    
    call_count = 0
    
    def eventually_successful_operation():
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise Exception("Temporary failure")
        return "success"
    
    result = db_manager.execute_with_retry(eventually_successful_operation)
    
    assert result == "success"
    assert call_count == 2


def test_execute_with_retry_all_failures():
    """Test execute_with_retry when all attempts fail."""
    db_manager = DatabaseManager()
    
    call_count = 0
    
    def failing_operation():
        nonlocal call_count
        call_count += 1
        raise ValueError("Persistent failure")
    
    with pytest.raises(ValueError, match="Persistent failure"):
        db_manager.execute_with_retry(failing_operation, max_retries=3)
    
    assert call_count == 3


def test_execute_with_retry_custom_max_retries():
    """Test execute_with_retry with custom max_retries."""
    db_manager = DatabaseManager()
    
    call_count = 0
    
    def failing_operation():
        nonlocal call_count
        call_count += 1
        raise Exception("Failure")
    
    with pytest.raises(Exception):
        db_manager.execute_with_retry(failing_operation, max_retries=5)
    
    assert call_count == 5


def test_multiple_log_entries_same_package():
    """Test logging multiple operations for the same package."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Insert a bin
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    db_manager.connection.commit()
    
    # Log multiple operations for same package
    timestamp1 = datetime.now()
    db_manager.log_bin_assignment('PKG999', 'BIN001', timestamp1, 'assigned')
    
    timestamp2 = datetime.now()
    db_manager.log_truck_loading('PKG999', 'TRUCK001', timestamp2, 'loaded')
    
    timestamp3 = datetime.now()
    db_manager.log_rollback('PKG999', timestamp3, 'rolled_back')
    
    # Verify all entries exist
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        WHERE tracking_id = 'PKG999'
        ORDER BY log_id
    """)
    rows = cursor.fetchall()
    
    assert len(rows) == 3
    assert rows[0]['operation_type'] == 'bin_assignment'
    assert rows[1]['operation_type'] == 'truck_loading'
    assert rows[2]['operation_type'] == 'rollback'
    
    db_manager.close()


def test_query_package_history():
    """Test querying package history by tracking ID."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Insert a bin
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    db_manager.connection.commit()
    
    # Log multiple operations for a package
    timestamp1 = datetime.now()
    db_manager.log_bin_assignment('PKG-HISTORY-001', 'BIN001', timestamp1, 'assigned')
    
    timestamp2 = datetime.now()
    db_manager.log_truck_loading('PKG-HISTORY-001', 'TRUCK001', timestamp2, 'loaded')
    
    timestamp3 = datetime.now()
    db_manager.log_rollback('PKG-HISTORY-001', timestamp3, 'rolled_back')
    
    # Query package history
    history = db_manager.query_package_history('PKG-HISTORY-001')
    
    # Verify results
    assert len(history) == 3
    assert all(entry['tracking_id'] == 'PKG-HISTORY-001' for entry in history)
    
    # Verify order (should be ordered by timestamp)
    assert history[0]['operation_type'] == 'bin_assignment'
    assert history[0]['bin_id'] == 'BIN001'
    assert history[0]['status'] == 'assigned'
    
    assert history[1]['operation_type'] == 'truck_loading'
    assert history[1]['truck_id'] == 'TRUCK001'
    assert history[1]['status'] == 'loaded'
    
    assert history[2]['operation_type'] == 'rollback'
    assert history[2]['status'] == 'rolled_back'
    
    db_manager.close()


def test_query_package_history_no_results():
    """Test querying package history for non-existent tracking ID."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Query for non-existent package
    history = db_manager.query_package_history('PKG-NONEXISTENT')
    
    # Should return empty list
    assert history == []
    
    db_manager.close()


def test_query_package_history_without_connection():
    """Test that query_package_history raises error without connection."""
    db_manager = DatabaseManager()
    
    with pytest.raises(RuntimeError, match="Database connection not established"):
        db_manager.query_package_history('PKG001')


def test_query_package_history_tracking_id_consistency():
    """Test that query_package_history verifies tracking ID consistency."""
    db_manager = DatabaseManager()
    db_manager.connect()
    
    # Insert a bin
    cursor = db_manager.connection.cursor()
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    db_manager.connection.commit()
    
    # Log operations with consistent tracking ID
    timestamp1 = datetime.now()
    db_manager.log_bin_assignment('PKG-CONSISTENT', 'BIN001', timestamp1, 'assigned')
    
    timestamp2 = datetime.now()
    db_manager.log_truck_loading('PKG-CONSISTENT', 'TRUCK001', timestamp2, 'loaded')
    
    # Query should succeed with consistent IDs
    history = db_manager.query_package_history('PKG-CONSISTENT')
    assert len(history) == 2
    assert all(entry['tracking_id'] == 'PKG-CONSISTENT' for entry in history)
    
    db_manager.close()
