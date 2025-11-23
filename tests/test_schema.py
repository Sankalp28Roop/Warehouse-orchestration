"""
Tests for database schema creation and constraints.
"""

import sqlite3
import pytest
from database.schema import DatabaseSchema
from database.manager import DatabaseManager


def test_schema_creation():
    """Test that schema creates tables correctly."""
    conn = sqlite3.connect(":memory:")
    DatabaseSchema.create_schema(conn)
    
    cursor = conn.cursor()
    
    # Check BinConfiguration table exists
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='BinConfiguration'
    """)
    assert cursor.fetchone() is not None
    
    # Check ShipmentLogs table exists
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='ShipmentLogs'
    """)
    assert cursor.fetchone() is not None
    
    conn.close()


def test_primary_key_constraint():
    """Test that primary key constraints are enforced."""
    conn = sqlite3.connect(":memory:")
    DatabaseSchema.create_schema(conn)
    
    cursor = conn.cursor()
    
    # Insert a bin
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    conn.commit()
    
    # Try to insert duplicate primary key
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
            VALUES ('BIN001', 100.0, 'A2', 'available')
        """)
    
    conn.close()


def test_foreign_key_constraint():
    """Test that foreign key constraints are enforced."""
    conn = sqlite3.connect(":memory:")
    DatabaseSchema.create_schema(conn)
    
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    
    # Try to insert shipment log with non-existent bin_id
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES ('TRK001', 'NONEXISTENT', NULL, '2024-01-01 10:00:00', 'assigned', 'bin_assignment')
        """)
    
    conn.close()


def test_database_manager_connection():
    """Test DatabaseManager connection and schema creation."""
    db_manager = DatabaseManager()
    conn = db_manager.connect()
    
    assert conn is not None
    assert db_manager.connection is not None
    
    # Verify tables exist
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master 
        WHERE type='table' AND name='BinConfiguration'
    """)
    assert cursor.fetchone() is not None
    
    db_manager.close()


def test_check_constraints():
    """Test that CHECK constraints are enforced."""
    conn = sqlite3.connect(":memory:")
    DatabaseSchema.create_schema(conn)
    
    cursor = conn.cursor()
    
    # Try to insert invalid status
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
            VALUES ('BIN001', 50.0, 'A1', 'invalid_status')
        """)
    
    # Try to insert invalid operation_type
    cursor.execute("""
        INSERT INTO BinConfiguration (bin_id, capacity, location_code, status)
        VALUES ('BIN001', 50.0, 'A1', 'available')
    """)
    conn.commit()
    
    with pytest.raises(sqlite3.IntegrityError):
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES ('TRK001', 'BIN001', NULL, '2024-01-01 10:00:00', 'assigned', 'invalid_operation')
        """)
    
    conn.close()
