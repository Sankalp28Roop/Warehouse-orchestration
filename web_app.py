"""
Flask web application for LogisTech Warehouse Orchestration System
"""
from flask import Flask, render_template, jsonify, request
from logimaster import LogiMaster
from models.package import Package
from models.truck import Truck
from database.manager import DatabaseManager
import os
from datetime import datetime

app = Flask(__name__)

# Initialize the system
db_manager = None
logimaster = None

def initialize_system():
    global db_manager, logimaster
    
    # Reset singleton
    LogiMaster._instance = None
    
    # Clean up any existing demo database
    if os.path.exists('warehouse_web.db'):
        os.remove('warehouse_web.db')
    
    # Initialize database
    db_manager = DatabaseManager('warehouse_web.db')
    db_manager.connect()
    
    # Create sample bins
    bins_data = [
        ('BIN-A1', 25, 'A-1', 'available'),
        ('BIN-A2', 50, 'A-2', 'available'),
        ('BIN-A3', 75, 'A-3', 'available'),
        ('BIN-B1', 100, 'B-1', 'available'),
        ('BIN-B2', 150, 'B-2', 'available'),
        ('BIN-C1', 200, 'C-1', 'available'),
    ]
    
    for bin_id, capacity, location, status in bins_data:
        db_manager.connection.execute(
            "INSERT INTO BinConfiguration (bin_id, capacity, location_code, status) VALUES (?, ?, ?, ?)",
            (bin_id, capacity, location, status)
        )
    db_manager.connection.commit()
    
    # Initialize LogiMaster
    logimaster = LogiMaster.get_instance()
    logimaster.initialize(db_manager)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/initialize', methods=['POST'])
def api_initialize():
    try:
        initialize_system()
        bins = [{'bin_id': b.bin_id, 'capacity': b.capacity, 'location': b.location_code, 
                 'occupied': b.occupied} for b in logimaster.bin_inventory]
        return jsonify({'success': True, 'bins': bins, 'message': 'System initialized successfully'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/bins', methods=['GET'])
def get_bins():
    if not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    bins = [{
        'bin_id': b.bin_id,
        'capacity': b.capacity,
        'location': b.location_code,
        'occupied': b.occupied,
        'current_package': b.current_package.tracking_id if b.current_package else None
    } for b in logimaster.bin_inventory]
    
    return jsonify({'success': True, 'bins': bins})

@app.route('/api/packages/create', methods=['POST'])
def create_package():
    if not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    data = request.json
    size = float(data.get('size', 50))
    destination = data.get('destination', 'Unknown')
    fragile_bundle_id = data.get('fragile_bundle_id')
    
    package = Package(size=size, destination=destination, fragile_bundle_id=fragile_bundle_id)
    logimaster.enqueue_package(package)
    
    return jsonify({
        'success': True,
        'package': {
            'tracking_id': package.tracking_id,
            'size': package.size,
            'destination': package.destination,
            'fragile_bundle_id': package.fragile_bundle_id
        },
        'queue_size': len(logimaster.conveyor_queue)
    })

@app.route('/api/packages/process', methods=['POST'])
def process_package():
    if not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    package = logimaster.process_next_package()
    if not package:
        return jsonify({'success': False, 'error': 'No packages in queue'})
    
    assigned_bin = logimaster.assign_bin(package)
    
    if assigned_bin:
        return jsonify({
            'success': True,
            'package': {
                'tracking_id': package.tracking_id,
                'size': package.size,
                'destination': package.destination
            },
            'bin': {
                'bin_id': assigned_bin.bin_id,
                'capacity': assigned_bin.capacity,
                'location': assigned_bin.location_code
            }
        })
    else:
        return jsonify({'success': False, 'error': 'No suitable bin found'})

@app.route('/api/truck/load', methods=['POST'])
def load_truck():
    if not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    data = request.json
    truck_id = data.get('truck_id', 'TRUCK-001')
    capacity = float(data.get('capacity', 200))
    packages_data = data.get('packages', [])
    
    truck = Truck(truck_id, capacity)
    packages = [Package(size=p['size'], destination=p['destination'], 
                       fragile_bundle_id=p.get('fragile_bundle_id'))
                for p in packages_data]
    
    loaded_packages = logimaster.load_truck(truck, packages)
    
    return jsonify({
        'success': True,
        'truck': {
            'truck_id': truck.truck_id,
            'capacity': truck.max_capacity,
            'current_load': truck.current_load,
            'utilization': round((truck.current_load / truck.max_capacity) * 100, 2)
        },
        'loaded_packages': [{
            'tracking_id': p.tracking_id,
            'size': p.size,
            'destination': p.destination,
            'fragile_bundle_id': p.fragile_bundle_id
        } for p in loaded_packages],
        'not_loaded': len(packages) - len(loaded_packages)
    })

@app.route('/api/truck/rollback', methods=['POST'])
def rollback_truck():
    if not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    data = request.json
    n = int(data.get('n', 1))
    truck_id = data.get('truck_id', 'TRUCK-001')
    capacity = float(data.get('capacity', 200))
    
    truck = Truck(truck_id, capacity)
    removed = logimaster.rollback_load(truck, n)
    
    return jsonify({
        'success': True,
        'removed_packages': [{
            'tracking_id': p.tracking_id,
            'size': p.size,
            'destination': p.destination
        } for p in removed],
        'stack_size': len(logimaster.loading_stack)
    })

@app.route('/api/logs', methods=['GET'])
def get_logs():
    if not db_manager:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    cursor = db_manager.connection.execute(
        "SELECT * FROM ShipmentLogs ORDER BY timestamp DESC LIMIT 50"
    )
    
    logs = []
    for row in cursor.fetchall():
        logs.append({
            'log_id': row[0],
            'tracking_id': row[1],
            'bin_id': row[2],
            'truck_id': row[3],
            'timestamp': row[4],
            'status': row[5],
            'operation_type': row[6]
        })
    
    return jsonify({'success': True, 'logs': logs})

@app.route('/api/stats', methods=['GET'])
def get_stats():
    if not db_manager or not logimaster:
        return jsonify({'success': False, 'error': 'System not initialized'})
    
    # Count operations
    cursor = db_manager.connection.execute(
        "SELECT operation_type, COUNT(*) FROM ShipmentLogs GROUP BY operation_type"
    )
    operations = {row[0]: row[1] for row in cursor.fetchall()}
    
    # Bin statistics
    occupied_bins = sum(1 for b in logimaster.bin_inventory if b.occupied)
    total_bins = len(logimaster.bin_inventory)
    
    return jsonify({
        'success': True,
        'stats': {
            'total_bins': total_bins,
            'occupied_bins': occupied_bins,
            'available_bins': total_bins - occupied_bins,
            'queue_size': len(logimaster.conveyor_queue),
            'stack_size': len(logimaster.loading_stack),
            'operations': operations
        }
    })

if __name__ == '__main__':
    print("\n" + "="*70)
    print("  LogisTech Warehouse Orchestration System - Web Interface")
    print("="*70)
    print("\n  Starting server at http://localhost:5001")
    print("  Press Ctrl+C to stop\n")
    print("="*70 + "\n")
    
    app.run(debug=True, port=5001)
