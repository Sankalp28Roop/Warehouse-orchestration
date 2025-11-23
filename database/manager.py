"""
Database manager for LogisTech warehouse orchestration system.
Handles database connections and operations with error handling.
"""

import sqlite3
from datetime import datetime
from typing import Optional, List, Dict, Callable, Any
from database.schema import DatabaseSchema


class DatabaseManager:
    """Manages database connections and operations with error handling."""
    
    def __init__(self, db_path: str = ":memory:"):
        """
        Initialize database manager.
        
        Args:
            db_path: Path to SQLite database file (default: in-memory)
        """
        self.db_path = db_path
        self.connection: Optional[sqlite3.Connection] = None
    
    def connect(self) -> sqlite3.Connection:
        """
        Establish database connection and create schema.
        
        Returns:
            SQLite database connection
        """
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        DatabaseSchema.create_schema(self.connection)
        return self.connection
    
    def close(self) -> None:
        """Close database connection."""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def load_bin_configuration(self) -> List[Dict]:
        """
        Load all bins from BinConfiguration table.
        
        Returns:
            List of bin configuration dictionaries
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")
        
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM BinConfiguration")
        rows = cursor.fetchall()
        
        return [dict(row) for row in rows]
    
    def log_bin_assignment(self, tracking_id: str, bin_id: str, 
                          timestamp: datetime, status: str) -> None:
        """
        Log package assignment to storage bin.
        
        Args:
            tracking_id: Package tracking identifier
            bin_id: Storage bin identifier
            timestamp: Operation timestamp
            status: Assignment status
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")
        
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES (?, ?, NULL, ?, ?, 'bin_assignment')
        """, (tracking_id, bin_id, timestamp, status))
        self.connection.commit()
    
    def log_truck_loading(self, tracking_id: str, truck_id: str,
                         timestamp: datetime, status: str) -> None:
        """
        Log package loading onto truck.
        
        Args:
            tracking_id: Package tracking identifier
            truck_id: Truck identifier
            timestamp: Operation timestamp
            status: Loading status
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")
        
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES (?, NULL, ?, ?, ?, 'truck_loading')
        """, (tracking_id, truck_id, timestamp, status))
        self.connection.commit()
    
    def log_rollback(self, tracking_id: str, timestamp: datetime, 
                    status: str) -> None:
        """
        Log rollback operation.
        
        Args:
            tracking_id: Package tracking identifier
            timestamp: Operation timestamp
            status: Rollback status
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")
        
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO ShipmentLogs 
            (tracking_id, bin_id, truck_id, timestamp, status, operation_type)
            VALUES (?, NULL, NULL, ?, ?, 'rollback')
        """, (tracking_id, timestamp, status))
        self.connection.commit()
    
    def query_package_history(self, tracking_id: str) -> List[Dict]:
        """
        Query all log entries for a specific tracking ID.
        Verifies tracking ID consistency across all records.
        
        Args:
            tracking_id: Package tracking identifier to query
            
        Returns:
            List of log entry dictionaries for the tracking ID, ordered by timestamp
            
        Raises:
            RuntimeError: If database connection not established
            ValueError: If tracking ID inconsistency detected in records
        """
        if not self.connection:
            raise RuntimeError("Database connection not established")
        
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT * FROM ShipmentLogs 
            WHERE tracking_id = ?
            ORDER BY timestamp ASC
        """, (tracking_id,))
        rows = cursor.fetchall()
        
        # Convert rows to dictionaries
        log_entries = [dict(row) for row in rows]
        
        # Verify tracking ID consistency across all records
        for entry in log_entries:
            if entry['tracking_id'] != tracking_id:
                raise ValueError(
                    f"Tracking ID inconsistency detected: expected '{tracking_id}', "
                    f"found '{entry['tracking_id']}' in log_id {entry['log_id']}"
                )
        
        return log_entries
    
    def execute_with_retry(self, operation: Callable, max_retries: int = 3) -> Any:
        """
        Execute database operation with retry logic.
        
        Args:
            operation: Callable to execute
            max_retries: Maximum number of retry attempts
            
        Returns:
            Result of operation
            
        Raises:
            Exception: If all retries fail
        """
        last_exception = None
        
        for attempt in range(max_retries):
            try:
                return operation()
            except Exception as e:
                last_exception = e
                if attempt < max_retries - 1:
                    # Could add exponential backoff here
                    continue
        
        raise last_exception
