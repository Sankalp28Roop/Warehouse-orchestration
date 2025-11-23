# 🏭 LogisTech Warehouse Orchestration System

A centralized warehouse orchestration system for managing inventory storage, optimizing truck loading operations, and maintaining complete operational tracking through a relational database.

![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![Tests](https://img.shields.io/badge/tests-108%20passing-brightgreen.svg)
![License](https://img.shields.io/badge/license-MIT-blue.svg)

## ✨ Features

- **🎯 Binary Search Bin Allocation**: O(log N) optimal storage bin assignment
- **🚚 Backtracking Truck Loading**: Intelligent package combination optimization
- **📦 FIFO Queue Processing**: Fair package processing in arrival order
- **↩️ LIFO Rollback Operations**: Undo loading operations with consistency
- **🔗 Fragile Bundle Support**: All-or-nothing loading for related packages
- **💾 Complete Database Logging**: Full audit trail of all operations
- **🌐 Web Interface**: Real-time visualization and control
- **✅ Property-Based Testing**: 20+ correctness properties validated with Hypothesis

## 🚀 Quick Start

### Installation

1. Clone the repository:
```bash
git clone https://github.com/YOUR_USERNAME/warehouse-orchestration.git
cd warehouse-orchestration
```

2. Install dependencies:
```bash
pip3 install -r requirements.txt
```

### Run the Web Interface

```bash
python3 web_app.py
```

Then open your browser to `http://localhost:5001`

### Run the Demo

```bash
python3 example_usage.py
```

### Run Tests

```bash
# Run all tests
python3 -m pytest tests/ -v

# Run only property-based tests
python3 -m pytest tests/ -k "property" -v

# Run with coverage
python3 -m pytest tests/ --cov=. --cov-report=html
```

## 📁 Project Structure

```
warehouse-orchestration/
├── models/                      # Data models
│   ├── package.py              # Package data class
│   ├── storage_bin.py          # StorageBin implementation
│   ├── storage_unit.py         # Abstract StorageUnit base class
│   └── truck.py                # Truck implementation
├── algorithms/                  # Core algorithms
│   └── backtracking_loader.py  # Backtracking truck loading algorithm
├── database/                    # Database layer
│   ├── schema.py               # Database schema definition
│   └── manager.py              # DatabaseManager with error handling
├── tests/                       # Comprehensive test suite
│   ├── test_logimaster.py      # LogiMaster singleton tests
│   ├── test_truck_loading.py   # Truck loading tests
│   ├── test_rollback.py        # Rollback operation tests
│   ├── test_database_*.py      # Database tests
│   └── test_integration.py     # End-to-end integration tests
├── templates/                   # Web interface templates
│   └── index.html              # Main web UI
├── .kiro/specs/                # Design specifications
│   └── warehouse-orchestration/
│       ├── requirements.md     # EARS-compliant requirements
│       ├── design.md           # Detailed design document
│       └── tasks.md            # Implementation task list
├── logimaster.py               # Main singleton controller
├── web_app.py                  # Flask web application
├── example_usage.py            # Demo script
└── requirements.txt            # Python dependencies
```

## 🎯 Core Algorithms

### Binary Search Best-Fit Allocation
Finds the smallest available bin with sufficient capacity in O(log N) time:
```python
def binary_search_best_fit(bins: List[StorageBin], package_size: float) -> Optional[StorageBin]:
    # Finds optimal bin using binary search on sorted bin list
```

### Backtracking Truck Loading
Optimizes package combinations to maximize truck utilization:
```python
def backtrack_load_truck(truck: Truck, packages: List[Package], ...) -> bool:
    # Recursively tries package combinations with constraint satisfaction
```

## 💾 Database Schema

### BinConfiguration Table
```sql
CREATE TABLE BinConfiguration (
    bin_id VARCHAR(50) PRIMARY KEY,
    capacity DECIMAL(10, 2) NOT NULL,
    location_code VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('available', 'occupied', 'maintenance'))
);
```

### ShipmentLogs Table
```sql
CREATE TABLE ShipmentLogs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id VARCHAR(50) NOT NULL,
    bin_id VARCHAR(50),
    truck_id VARCHAR(50),
    timestamp DATETIME NOT NULL,
    status VARCHAR(50) NOT NULL,
    operation_type VARCHAR(20) NOT NULL CHECK (operation_type IN ('bin_assignment', 'truck_loading', 'rollback')),
    FOREIGN KEY (bin_id) REFERENCES BinConfiguration(bin_id)
);
```

## 🧪 Testing

The project includes comprehensive testing with 108 tests:

- **Unit Tests**: Test individual components and functions
- **Property-Based Tests**: Validate correctness properties across random inputs using Hypothesis
- **Integration Tests**: Verify end-to-end workflows

### Key Correctness Properties

1. **Singleton Uniqueness**: Only one LogiMaster instance exists
2. **FIFO Queue Ordering**: Packages processed in arrival order
3. **Best-Fit Allocation**: Smallest suitable bin always selected
4. **Truck Capacity Constraint**: Never exceed truck capacity
5. **LIFO Rollback Ordering**: Packages removed in reverse order
6. **Fragile Bundle Atomicity**: All bundle packages loaded together or none
7. **Database Consistency**: All operations logged correctly
8. **Tracking ID Uniqueness**: No duplicate tracking IDs
9. **And 12 more properties...**

## 🌐 Web Interface

The web interface provides:

- **Real-time Statistics**: Live counters for bins, queue, and stack
- **Visual Bin Grid**: Color-coded storage bin status
- **Package Management**: Create and process packages
- **Truck Loading**: Interactive truck loading with utilization metrics
- **Operation Logs**: Real-time feed of all operations
- **Auto-refresh**: Updates every 5 seconds

## 📊 Example Usage

```python
from logimaster import LogiMaster
from models.package import Package
from models.truck import Truck

# Initialize system
lm = LogiMaster.get_instance()
lm.initialize()

# Create and queue packages
pkg = Package(size=50, destination="New York")
lm.enqueue_package(pkg)

# Process package and assign to bin
package = lm.process_next_package()
bin_assigned = lm.assign_bin(package)

# Load truck
truck = Truck("TRUCK-001", max_capacity=500)
packages = [Package(size=100, destination="NYC") for _ in range(3)]
loaded = lm.load_truck(truck, packages)

# Rollback if needed
removed = lm.rollback_load(truck, n=2)
```

## 🛠️ Requirements

- Python 3.8+
- Flask 2.0+ (for web interface)
- Hypothesis 6.0+ (for property-based testing)
- Pytest 7.0+ (for testing)

## 📝 License

MIT License - feel free to use this project for learning or commercial purposes.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📧 Contact

For questions or feedback, please open an issue on GitHub.
