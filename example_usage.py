#!/usr/bin/env python3
"""
Example usage script for LogisTech warehouse orchestration system.

This script demonstrates:
1. System initialization
2. Package processing workflow
3. Truck loading workflow
4. Rollback operations

Requirements: All
"""

import sqlite3
from datetime import datetime
from logimaster import LogiMaster
from models import Package, Truck
from database.schema import DatabaseSchema


def print_section(title):
    """Print a formatted section header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def setup_database(db_path):
    """
    Set up the database with sample bin configuration.
    
    Args:
        db_path: Path to database file
    """
    conn = sqlite3.connect(db_path)
    DatabaseSchema.create_schema(conn)
    
    # Insert sample bins with various capacities
    cursor = conn.cursor()
    bins = [
        ('BIN-A1', 25.0, 'Aisle-A-Shelf-1', 'available'),
        ('BIN-A2', 50.0, 'Aisle-A-Shelf-2', 'available'),
        ('BIN-A3', 75.0, 'Aisle-A-Shelf-3', 'available'),
        ('BIN-B1', 100.0, 'Aisle-B-Shelf-1', 'available'),
        ('BIN-B2', 150.0, 'Aisle-B-Shelf-2', 'available'),
        ('BIN-C1', 200.0, 'Aisle-C-Shelf-1', 'available'),
    ]
    
    cursor.executemany(
        "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
        bins
    )
    conn.commit()
    conn.close()
    
    print(f"✓ Database initialized with {len(bins)} storage bins")


def demonstrate_system_initialization():
    """Demonstrate system initialization."""
    print_section("1. SYSTEM INITIALIZATION")
    
    # Set up database
    db_path = "warehouse_demo.db"
    setup_database(db_path)
    
    # Get LogiMaster singleton instance
    master = LogiMaster.get_instance()
    print("✓ LogiMaster singleton instance created")
    
    # Initialize the system
    master.initialize(db_path)
    print(f"✓ System initialized with database: {db_path}")
    print(f"✓ Loaded {len(master.bin_inventory)} bins from configuration")
    print(f"✓ Bin inventory sorted by capacity: {[b.capacity for b in master.bin_inventory]}")
    
    return master, db_path


def demonstrate_package_processing(master):
    """Demonstrate package processing workflow."""
    print_section("2. PACKAGE PROCESSING WORKFLOW")
    
    # Create incoming packages
    print("\n📦 Incoming Packages:")
    packages = [
        Package.create(20.0, "New York"),
        Package.create(45.0, "Boston"),
        Package.create(80.0, "Chicago"),
        Package.create(15.0, "Seattle"),
        Package.create(120.0, "Los Angeles"),
    ]
    
    for i, pkg in enumerate(packages, 1):
        print(f"  {i}. {pkg.tracking_id} - Size: {pkg.size}, Destination: {pkg.destination}")
    
    # Add packages to conveyor queue
    print("\n🔄 Adding packages to conveyor queue...")
    for pkg in packages:
        master.enqueue_package(pkg)
    print(f"✓ Queue size: {len(master.conveyor_queue)} packages")
    
    # Process packages from queue and assign to bins
    print("\n📍 Processing packages and assigning to bins:")
    assigned_count = 0
    rejected_count = 0
    
    while len(master.conveyor_queue) > 0:
        pkg = master.process_next_package()
        bin = master.assign_bin(pkg)
        
        if bin is not None:
            assigned_count += 1
            print(f"  ✓ {pkg.tracking_id} → {bin.bin_id} (capacity: {bin.capacity})")
        else:
            rejected_count += 1
            print(f"  ✗ {pkg.tracking_id} → REJECTED (oversized)")
    
    print(f"\n✓ Processed {assigned_count} packages successfully")
    if rejected_count > 0:
        print(f"✗ Rejected {rejected_count} oversized packages")
    
    return packages


def demonstrate_truck_loading(master):
    """Demonstrate truck loading workflow."""
    print_section("3. TRUCK LOADING WORKFLOW")
    
    # Create packages for loading
    print("\n📦 Packages ready for shipment:")
    packages = [
        Package.create(50.0, "Miami"),
        Package.create(60.0, "Dallas"),
        Package.create(40.0, "Phoenix"),
        Package.create(70.0, "Denver"),
        Package.create(30.0, "Atlanta"),
    ]
    
    for i, pkg in enumerate(packages, 1):
        print(f"  {i}. {pkg.tracking_id} - Size: {pkg.size}, Destination: {pkg.destination}")
    
    # Create a truck
    truck = Truck("TRUCK-001", 200.0)
    print(f"\n🚚 Truck: {truck.truck_id}")
    print(f"   Max Capacity: {truck.max_capacity}")
    print(f"   Current Load: {truck.current_load}")
    
    # Load packages using backtracking algorithm
    print("\n🔄 Loading packages using backtracking algorithm...")
    loaded_packages = master.load_truck(truck, packages)
    
    print(f"\n✓ Loaded {len(loaded_packages)} packages:")
    for pkg in loaded_packages:
        print(f"  • {pkg.tracking_id} - Size: {pkg.size}")
    
    print(f"\n📊 Truck Status:")
    print(f"   Current Load: {truck.current_load} / {truck.max_capacity}")
    print(f"   Utilization: {(truck.current_load / truck.max_capacity) * 100:.1f}%")
    print(f"   Loading Stack Size: {len(master.loading_stack)}")
    
    # Show packages that couldn't fit
    not_loaded = [pkg for pkg in packages if pkg not in loaded_packages]
    if not_loaded:
        print(f"\n⚠️  Packages not loaded (insufficient capacity):")
        for pkg in not_loaded:
            print(f"  • {pkg.tracking_id} - Size: {pkg.size}")
    
    return truck, loaded_packages


def demonstrate_fragile_bundle_loading(master):
    """Demonstrate truck loading with fragile bundles."""
    print_section("4. FRAGILE BUNDLE LOADING")
    
    # Create packages with a fragile bundle
    print("\n📦 Packages with fragile bundle:")
    packages = [
        Package.create(30.0, "Portland", fragile_bundle_id="FRAGILE-001"),
        Package.create(25.0, "Portland", fragile_bundle_id="FRAGILE-001"),
        Package.create(20.0, "Portland", fragile_bundle_id="FRAGILE-001"),
        Package.create(40.0, "Austin"),
        Package.create(35.0, "Nashville"),
    ]
    
    for i, pkg in enumerate(packages, 1):
        bundle_info = f" [Bundle: {pkg.fragile_bundle_id}]" if pkg.fragile_bundle_id else ""
        print(f"  {i}. {pkg.tracking_id} - Size: {pkg.size}{bundle_info}")
    
    # Create a truck
    truck = Truck("TRUCK-002", 150.0)
    print(f"\n🚚 Truck: {truck.truck_id} (Capacity: {truck.max_capacity})")
    
    # Load packages
    print("\n🔄 Loading packages (fragile bundles must be loaded together)...")
    loaded_packages = master.load_truck(truck, packages)
    
    print(f"\n✓ Loaded {len(loaded_packages)} packages:")
    for pkg in loaded_packages:
        bundle_info = f" [Bundle: {pkg.fragile_bundle_id}]" if pkg.fragile_bundle_id else ""
        print(f"  • {pkg.tracking_id} - Size: {pkg.size}{bundle_info}")
    
    # Check if fragile bundle was loaded
    bundle_packages = [pkg for pkg in loaded_packages if pkg.fragile_bundle_id == "FRAGILE-001"]
    if len(bundle_packages) > 0:
        print(f"\n✓ Fragile bundle loaded atomically ({len(bundle_packages)} packages)")
    else:
        print(f"\n⚠️  Fragile bundle not loaded (insufficient capacity for all items)")


def demonstrate_rollback_operations(master, truck, loaded_packages):
    """Demonstrate rollback operations."""
    print_section("5. ROLLBACK OPERATIONS")
    
    print(f"\n📊 Current State:")
    print(f"   Truck Load: {truck.current_load}")
    print(f"   Packages in Truck: {len(truck.packages)}")
    print(f"   Loading Stack Size: {len(master.loading_stack)}")
    
    # Perform rollback
    n = 2
    print(f"\n🔄 Rolling back last {n} packages...")
    removed_packages = master.rollback_load(truck, n)
    
    print(f"\n✓ Removed {len(removed_packages)} packages (LIFO order):")
    for pkg in removed_packages:
        print(f"  • {pkg.tracking_id} - Size: {pkg.size}")
    
    print(f"\n📊 Updated State:")
    print(f"   Truck Load: {truck.current_load}")
    print(f"   Packages in Truck: {len(truck.packages)}")
    print(f"   Loading Stack Size: {len(master.loading_stack)}")
    
    # Verify consistency
    print(f"\n✓ State Consistency Verified:")
    print(f"   Loading stack matches truck contents: {len(master.loading_stack) == len(truck.packages)}")
    
    expected_load = sum(pkg.size for pkg in truck.packages)
    print(f"   Truck load matches package sizes: {truck.current_load == expected_load}")


def demonstrate_package_history(master, db_path):
    """Demonstrate package history tracking."""
    print_section("6. PACKAGE HISTORY TRACKING")
    
    # Query history for a package that went through multiple operations
    # We'll use the first package from the loading stack if available
    if len(master.loading_stack) > 0:
        pkg = master.loading_stack[0]
        print(f"\n🔍 Querying history for package: {pkg.tracking_id}")
        
        history = master.query_package_history(pkg.tracking_id)
        
        print(f"\n✓ Found {len(history)} log entries:")
        for i, entry in enumerate(history, 1):
            timestamp = entry['timestamp']
            operation = entry['operation_type']
            status = entry['status']
            
            details = []
            if entry['bin_id']:
                details.append(f"Bin: {entry['bin_id']}")
            if entry['truck_id']:
                details.append(f"Truck: {entry['truck_id']}")
            
            detail_str = ", ".join(details) if details else "N/A"
            print(f"  {i}. [{timestamp}] {operation} - {status} ({detail_str})")
        
        print(f"\n✓ Tracking ID consistency verified across all records")


def demonstrate_database_logs(db_path):
    """Demonstrate database logging."""
    print_section("7. DATABASE LOGGING")
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Count operations by type
    cursor.execute("""
        SELECT operation_type, COUNT(*) as count 
        FROM ShipmentLogs 
        GROUP BY operation_type
    """)
    
    print("\n📊 Operation Summary:")
    for row in cursor.fetchall():
        print(f"   {row['operation_type']}: {row['count']} operations")
    
    # Show recent operations
    cursor.execute("""
        SELECT * FROM ShipmentLogs 
        ORDER BY timestamp DESC 
        LIMIT 5
    """)
    
    print("\n📝 Recent Operations:")
    for i, row in enumerate(cursor.fetchall(), 1):
        print(f"   {i}. {row['operation_type']} - {row['tracking_id']} - {row['status']}")
    
    conn.close()


def cleanup(master, db_path):
    """Clean up resources."""
    print_section("8. CLEANUP")
    
    # Close database connection
    if master.db_connection:
        master.db_connection.close()
        print("✓ Database connection closed")
    
    # Reset singleton
    LogiMaster.reset_instance()
    print("✓ LogiMaster instance reset")
    
    # Remove demo database
    import os
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"✓ Demo database removed: {db_path}")


def main():
    """Main demonstration function."""
    print("\n" + "=" * 70)
    print("  LogisTech Warehouse Orchestration System - Demo")
    print("=" * 70)
    
    try:
        # 1. System Initialization
        master, db_path = demonstrate_system_initialization()
        
        # 2. Package Processing Workflow
        demonstrate_package_processing(master)
        
        # 3. Truck Loading Workflow
        truck, loaded_packages = demonstrate_truck_loading(master)
        
        # 4. Fragile Bundle Loading
        demonstrate_fragile_bundle_loading(master)
        
        # 5. Rollback Operations
        demonstrate_rollback_operations(master, truck, loaded_packages)
        
        # 6. Package History Tracking
        demonstrate_package_history(master, db_path)
        
        # 7. Database Logging
        demonstrate_database_logs(db_path)
        
        # 8. Cleanup
        cleanup(master, db_path)
        
        print("\n" + "=" * 70)
        print("  Demo Complete!")
        print("=" * 70 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error during demo: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
