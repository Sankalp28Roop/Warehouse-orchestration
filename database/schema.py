"""
Database schema definition for LogisTech warehouse orchestration system.
Defines BinConfiguration and ShipmentLogs tables with constraints.
"""

import sqlite3
from typing import Optional


class DatabaseSchema:
    """Manages database schema creation and initialization."""
    
    @staticmethod
    def create_schema(connection: sqlite3.Connection) -> None:
        """
        Create database schema with BinConfiguration and ShipmentLogs tables.
        Enforces primary key and foreign key constraints.
        
        Args:
            connection: SQLite database connection
        """
        cursor = connection.cursor()
        
        # Enable foreign key constraints (required for SQLite)
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Create BinConfiguration table
        # Requirements: 9.1, 9.3
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS BinConfiguration (
                bin_id VARCHAR(50) PRIMARY KEY,
                capacity DECIMAL(10, 2) NOT NULL,
                location_code VARCHAR(50) NOT NULL,
                status VARCHAR(20) NOT NULL CHECK (status IN ('available', 'occupied', 'maintenance'))
            )
        """)
        
        # Create ShipmentLogs table
        # Requirements: 9.2, 9.3, 9.4
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ShipmentLogs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_id VARCHAR(50) NOT NULL,
                bin_id VARCHAR(50),
                truck_id VARCHAR(50),
                timestamp DATETIME NOT NULL,
                status VARCHAR(50) NOT NULL,
                operation_type VARCHAR(20) NOT NULL CHECK (operation_type IN ('bin_assignment', 'truck_loading', 'rollback')),
                FOREIGN KEY (bin_id) REFERENCES BinConfiguration(bin_id)
            )
        """)
        
        connection.commit()
    
    @staticmethod
    def drop_schema(connection: sqlite3.Connection) -> None:
        """
        Drop all tables from the database.
        Useful for testing and cleanup.
        
        Args:
            connection: SQLite database connection
        """
        cursor = connection.cursor()
        cursor.execute("DROP TABLE IF EXISTS ShipmentLogs")
        cursor.execute("DROP TABLE IF EXISTS BinConfiguration")
        connection.commit()
    
    @staticmethod
    def initialize_test_data(connection: sqlite3.Connection) -> None:
        """
        Initialize database with sample bin configuration data.
        Useful for testing and development.
        
        Args:
            connection: SQLite database connection
        """
        cursor = connection.cursor()
        
        # Sample bin data
        test_bins = [
            ('BIN001', 10.0, 'A1', 'available'),
            ('BIN002', 25.0, 'A2', 'available'),
            ('BIN003', 50.0, 'B1', 'available'),
            ('BIN004', 75.0, 'B2', 'available'),
            ('BIN005', 100.0, 'C1', 'available'),
        ]
        
        cursor.executemany(
            "INSERT OR IGNORE INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
            test_bins
        )
        
        connection.commit()
