# Design Document

## Overview

LogisTech is a warehouse orchestration system built around a singleton controller (LogiMaster) that coordinates three primary workflows: package arrival and storage allocation, truck loading optimization, and comprehensive database logging. The system leverages efficient algorithms (binary search for bin allocation, backtracking for truck loading) and appropriate data structures (queues for FIFO processing, stacks for LIFO loading) to manage warehouse operations.

The architecture emphasizes:
- **Centralized control** through the singleton LogiMaster
- **Algorithmic efficiency** with O(log N) bin allocation and backtracking optimization
- **Data consistency** through transactional database operations
- **Extensibility** via abstract base classes for storage units

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "LogiMaster (Singleton)"
        BinList[Sorted Bin Inventory]
        ConveyorQ[Conveyor Queue FIFO]
        LoadingS[Loading Stack LIFO]
        DB[(Database Connection)]
    end
    
    Package[Incoming Package] --> ConveyorQ
    ConveyorQ --> BinAlloc[Binary Search Allocator]
    BinAlloc --> BinList
    BinList --> DB
    
    LoadingS --> Backtrack[Backtracking Loader]
    Backtrack --> Truck[Truck]
    Truck --> DB
    
    DB --> BinConfig[(Bin Configuration)]
    DB --> ShipLog[(Shipment Logs)]
```

### Component Interaction Flow

1. **Package Arrival**: Packages enter the conveyor queue in arrival order
2. **Bin Allocation**: Binary search finds optimal storage bin from sorted inventory
3. **Database Logging**: All allocations recorded with timestamps
4. **Truck Loading**: Backtracking algorithm optimizes package combinations
5. **Rollback Support**: Stack-based loading enables LIFO removal for corrections

## Components and Interfaces

### LogiMaster (Singleton)

The central orchestrator managing all warehouse operations.

**Attributes:**
- `bin_inventory: List[StorageBin]` - Sorted list of storage bins (sorted by capacity)
- `conveyor_queue: Queue[Package]` - FIFO queue for incoming packages
- `loading_stack: Stack[Package]` - LIFO stack for truck loading operations
- `db_connection: DatabaseConnection` - SQL database connection
- `_instance: LogiMaster` - Singleton instance (class variable)

**Methods:**
- `get_instance() -> LogiMaster` - Returns singleton instance, creates if needed
- `initialize() -> None` - Establishes database connection, loads bin configuration
- `assign_bin(package: Package) -> Optional[StorageBin]` - Uses binary search to find best-fit bin
- `load_truck(truck: Truck, packages: List[Package]) -> List[Package]` - Uses backtracking to load truck optimally
- `rollback_load(truck: Truck, n: int) -> List[Package]` - Removes last n packages from loading stack
- `enqueue_package(package: Package) -> None` - Adds package to conveyor queue
- `process_next_package() -> Optional[Package]` - Removes and returns next package from queue

### StorageUnit (Abstract Base Class)

Abstract interface for entities that store packages.

**Methods:**
- `occupy_space(amount: float) -> bool` - Abstract method to occupy space
- `free_space(amount: float) -> None` - Abstract method to free space
- `get_available_capacity() -> float` - Abstract method returning available space
- `get_total_capacity() -> float` - Abstract method returning total capacity

### StorageBin (Concrete Class)

Represents a physical warehouse storage location.

**Attributes:**
- `bin_id: str` - Unique identifier
- `capacity: float` - Maximum storage capacity
- `location_code: str` - Physical location in warehouse
- `occupied: bool` - Whether bin is currently occupied
- `current_package: Optional[Package]` - Package currently stored (if any)

**Methods:**
- `occupy_space(amount: float) -> bool` - Marks bin as occupied if capacity sufficient
- `free_space(amount: float) -> None` - Marks bin as available
- `get_available_capacity() -> float` - Returns capacity if unoccupied, else 0
- `get_total_capacity() -> float` - Returns total capacity
- `__lt__(other: StorageBin) -> bool` - Comparison for sorting by capacity
- `__eq__(other: StorageBin) -> bool` - Equality comparison
- `__le__(other: StorageBin) -> bool` - Less than or equal comparison

### Truck (Concrete Class)

Represents a delivery vehicle with loading capacity.

**Attributes:**
- `truck_id: str` - Unique identifier
- `max_capacity: float` - Maximum loading capacity
- `current_load: float` - Current total load
- `packages: List[Package]` - List of loaded packages

**Methods:**
- `can_fit(package: Package) -> bool` - Checks if package fits in remaining capacity
- `add_package(package: Package) -> bool` - Adds package if it fits
- `remove_package(package: Package) -> bool` - Removes package and updates load
- `occupy_space(amount: float) -> bool` - Increases current load if within capacity
- `free_space(amount: float) -> None` - Decreases current load
- `get_available_capacity() -> float` - Returns remaining capacity
- `get_total_capacity() -> float` - Returns max capacity

### Package (Data Class)

Represents an item to be stored and shipped.

**Attributes:**
- `tracking_id: str` - Unique tracking identifier
- `size: float` - Package size/volume
- `destination: str` - Delivery destination
- `fragile_bundle_id: Optional[str]` - Identifier for fragile bundle grouping (if applicable)

### DatabaseManager

Handles all database operations with error handling.

**Methods:**
- `connect() -> DatabaseConnection` - Establishes database connection
- `load_bin_configuration() -> List[Dict]` - Loads all bins from database
- `log_bin_assignment(tracking_id: str, bin_id: str, timestamp: datetime, status: str) -> None`
- `log_truck_loading(tracking_id: str, truck_id: str, timestamp: datetime, status: str) -> None`
- `log_rollback(tracking_id: str, timestamp: datetime, status: str) -> None`
- `execute_with_retry(operation: Callable, max_retries: int = 3) -> Any` - Wraps operations with error handling

## Data Models

### Database Schema

**BinConfiguration Table:**
```sql
CREATE TABLE BinConfiguration (
    bin_id VARCHAR(50) PRIMARY KEY,
    capacity DECIMAL(10, 2) NOT NULL,
    location_code VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('available', 'occupied', 'maintenance'))
);
```

**ShipmentLogs Table:**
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

### In-Memory Data Structures

**Conveyor Queue (FIFO):**
- Implementation: `collections.deque` in Python or `queue.Queue`
- Operations: `enqueue()` O(1), `dequeue()` O(1)

**Loading Stack (LIFO):**
- Implementation: Python `list` with append/pop or `collections.deque`
- Operations: `push()` O(1), `pop()` O(1)

**Sorted Bin Inventory:**
- Implementation: Python `list` maintained in sorted order
- Sorting key: bin capacity
- Used for binary search operations

## Algorithms

### Binary Search for Best-Fit Bin Allocation

**Purpose:** Find the smallest bin with capacity ≥ package size in O(log N) time.

**Algorithm:**
```python
def binary_search_best_fit(bins: List[StorageBin], package_size: float) -> Optional[StorageBin]:
    """
    Find smallest available bin that can fit the package.
    Bins must be sorted by capacity.
    """
    left, right = 0, len(bins) - 1
    result = None
    
    while left <= right:
        mid = (left + right) // 2
        
        if bins[mid].get_available_capacity() >= package_size:
            result = bins[mid]
            right = mid - 1  # Look for smaller bin
        else:
            left = mid + 1
    
    return result
```

**Complexity:** O(log N) where N is the number of bins

**Invariants:**
- Bin list must remain sorted by capacity
- Only available bins should be considered

### Backtracking Algorithm for Truck Loading

**Purpose:** Find optimal package combinations that maximize truck utilization while respecting constraints.

**Algorithm:**
```python
def backtrack_load_truck(truck: Truck, packages: List[Package], 
                         index: int, current_load: List[Package],
                         fragile_bundles: Dict[str, List[Package]]) -> bool:
    """
    Recursively try package combinations to maximize truck load.
    Ensures fragile bundles are kept together.
    """
    # Base case: all packages considered
    if index >= len(packages):
        return True
    
    package = packages[index]
    
    # Try including this package
    if truck.can_fit(package):
        # Check fragile bundle constraint
        if package.fragile_bundle_id:
            bundle = fragile_bundles[package.fragile_bundle_id]
            if all(truck.can_fit(p) for p in bundle):
                # Load entire bundle
                for p in bundle:
                    truck.add_package(p)
                    current_load.append(p)
                
                if backtrack_load_truck(truck, packages, index + len(bundle), 
                                       current_load, fragile_bundles):
                    return True
                
                # Backtrack: remove bundle
                for p in bundle:
                    truck.remove_package(p)
                    current_load.pop()
        else:
            truck.add_package(package)
            current_load.append(package)
            
            if backtrack_load_truck(truck, packages, index + 1, 
                                   current_load, fragile_bundles):
                return True
            
            # Backtrack
            truck.remove_package(package)
            current_load.pop()
    
    # Try excluding this package
    return backtrack_load_truck(truck, packages, index + 1, 
                                current_load, fragile_bundles)
```

**Complexity:** O(2^N) worst case, but pruning significantly reduces search space

**Constraints:**
- Packages must fit within truck capacity
- Fragile bundles must be loaded together or not at all

### Rollback Operation

**Purpose:** Remove last N packages from loading stack in LIFO order.

**Algorithm:**
```python
def rollback_load(truck: Truck, n: int) -> List[Package]:
    """
    Remove last n packages from loading stack.
    Updates truck load and logs rollback.
    """
    removed_packages = []
    
    for _ in range(min(n, len(loading_stack))):
        package = loading_stack.pop()
        truck.remove_package(package)
        removed_packages.append(package)
        
        # Log rollback operation
        db_manager.log_rollback(package.tracking_id, datetime.now(), 'rolled_back')
    
    return removed_packages
```

**Complexity:** O(N) where N is the number of packages to remove

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Singleton instance uniqueness
*For any* sequence of calls to `get_instance()`, all returned references should point to the same LogiMaster object.
**Validates: Requirements 1.1**

### Property 2: Bin inventory sorted invariant
*For any* state of the LogiTech System after initialization, the bin inventory list should be sorted in ascending order by capacity.
**Validates: Requirements 1.3**

### Property 3: Best-fit bin allocation
*For any* package and available bin inventory, if a bin is assigned, it should be the smallest bin with capacity greater than or equal to the package size.
**Validates: Requirements 2.1**

### Property 4: Bin occupation after assignment
*For any* package successfully assigned to a bin, that bin should be marked as occupied immediately after assignment.
**Validates: Requirements 2.2**

### Property 5: Database logging for bin assignments
*For any* package assigned to a storage bin, the Shipment Log table should contain a record with the package's tracking ID, bin ID, timestamp, and status.
**Validates: Requirements 2.3**

### Property 6: Oversized package rejection
*For any* package with size larger than all available bin capacities, the assignment operation should return an error status and not modify any bin state.
**Validates: Requirements 2.4**

### Property 7: FIFO queue ordering
*For any* sequence of packages enqueued to the conveyor, dequeuing them should produce the same sequence in the same order.
**Validates: Requirements 3.2, 3.3**

### Property 8: Truck capacity constraint
*For any* truck loading operation result, the sum of all loaded package sizes should be less than or equal to the truck's maximum capacity.
**Validates: Requirements 4.1**

### Property 9: Loading stack and truck consistency
*For any* package added to a truck, the package should also appear in the loading stack, and the truck's current load should increase by the package size.
**Validates: Requirements 4.2**

### Property 10: Fragile bundle atomicity
*For any* fragile bundle, either all packages in the bundle are loaded on the same truck, or none of them are loaded on that truck.
**Validates: Requirements 4.4**

### Property 11: Database logging for truck loading
*For any* completed truck loading operation, all loaded packages should have records in the Shipment Log table with the truck ID, timestamp, and status.
**Validates: Requirements 4.5**

### Property 12: LIFO rollback ordering
*For any* rollback operation with parameter N, the N removed packages should be the last N packages added to the loading stack, in reverse order of addition.
**Validates: Requirements 5.1**

### Property 13: Rollback consistency invariant
*For any* rollback operation, the loading stack contents should exactly match the truck's package list, and the truck's current load should equal the sum of package sizes in the stack.
**Validates: Requirements 5.2, 5.4**

### Property 14: Database logging for rollbacks
*For any* rollback operation, all removed packages should have rollback records in the Shipment Log table with timestamp and rollback status.
**Validates: Requirements 5.3**

### Property 15: Database error handling consistency
*For any* database operation that fails with an exception, the system state (bin inventory, loading stack, truck state) should remain unchanged from before the operation.
**Validates: Requirements 6.4**

### Property 16: Bin comparison by capacity
*For any* two storage bins A and B, A < B should be true if and only if A's capacity is less than B's capacity.
**Validates: Requirements 7.4**

### Property 17: Tracking ID uniqueness
*For any* two distinct packages created by the system, their tracking IDs should be different.
**Validates: Requirements 8.1**

### Property 18: Tracking ID consistency across logs
*For any* package with multiple database log entries, all entries should use the identical tracking ID value.
**Validates: Requirements 8.3, 8.4**

### Property 19: Primary key constraint enforcement
*For any* attempt to insert a duplicate primary key into BinConfiguration or ShipmentLogs tables, the database should reject the operation with a constraint violation error.
**Validates: Requirements 9.3**

### Property 20: Foreign key constraint enforcement
*For any* attempt to insert a ShipmentLog record with a bin_id that doesn't exist in BinConfiguration, the database should reject the operation with a foreign key violation error.
**Validates: Requirements 9.4**

## Error Handling

### Database Error Handling

All database operations are wrapped in try-except blocks with the following strategy:

1. **Connection Failures**: Retry up to 3 times with exponential backoff
2. **Constraint Violations**: Log error and return error status to caller
3. **Transaction Failures**: Rollback transaction and maintain system state consistency
4. **Query Failures**: Log error and return empty result or error status

### Operational Error Handling

1. **Bin Allocation Failures**: Return None when no suitable bin exists
2. **Truck Loading Failures**: Return partial load list when optimization cannot fit all packages
3. **Rollback Errors**: Validate N parameter and handle stack underflow gracefully
4. **Queue/Stack Errors**: Check for empty structures before pop operations

### Error Recovery

The system maintains consistency through:
- **Atomic operations**: Database writes are transactional
- **State validation**: Check invariants before and after operations
- **Rollback support**: LIFO stack enables operation reversal
- **Logging**: All operations logged for audit trail and debugging

## Testing Strategy

### Unit Testing

Unit tests will verify specific behaviors and edge cases:

**LogiMaster Tests:**
- Singleton pattern enforcement (multiple get_instance calls)
- Initialization loads database configuration correctly
- Empty queue/stack handling

**Binary Search Tests:**
- Finds correct bin for various package sizes
- Handles empty bin list
- Handles all bins occupied
- Handles package larger than all bins

**Backtracking Tests:**
- Loads packages within capacity
- Respects fragile bundle constraints
- Handles empty package list
- Handles single package larger than truck

**Rollback Tests:**
- Removes correct number of packages
- Handles N larger than stack size
- Handles empty stack

**Database Tests:**
- Schema creation with constraints
- Successful inserts and queries
- Constraint violation handling
- Connection failure recovery

### Property-Based Testing

Property-based tests will verify universal correctness properties across many randomly generated inputs. We will use **Hypothesis** for Python as the property-based testing library.

**Configuration:**
- Each property test should run a minimum of 100 iterations
- Each test must be tagged with a comment referencing the design document property
- Tag format: `# Feature: warehouse-orchestration, Property {number}: {property_text}`

**Property Test Coverage:**

1. **Singleton uniqueness** (Property 1): Generate multiple get_instance calls, verify same object
2. **Bin sorting invariant** (Property 2): Generate random bin operations, verify list stays sorted
3. **Best-fit allocation** (Property 3): Generate random packages and bins, verify optimal selection
4. **Bin occupation** (Property 4): Generate random assignments, verify occupation flag
5. **Assignment logging** (Property 5): Generate random assignments, verify database records
6. **Oversized rejection** (Property 6): Generate oversized packages, verify rejection
7. **FIFO ordering** (Property 7): Generate random package sequences, verify queue order
8. **Capacity constraint** (Property 8): Generate random truck loads, verify capacity respected
9. **Stack-truck consistency** (Property 9): Generate random loading operations, verify consistency
10. **Bundle atomicity** (Property 10): Generate random bundles, verify all-or-nothing loading
11. **Loading logging** (Property 11): Generate random truck loads, verify database records
12. **LIFO rollback** (Property 12): Generate random rollbacks, verify reverse order
13. **Rollback consistency** (Property 13): Generate random rollbacks, verify state consistency
14. **Rollback logging** (Property 14): Generate random rollbacks, verify database records
15. **Error consistency** (Property 15): Generate database failures, verify state unchanged
16. **Bin comparison** (Property 16): Generate random bin pairs, verify comparison correctness
17. **ID uniqueness** (Property 17): Generate many packages, verify unique tracking IDs
18. **ID consistency** (Property 18): Generate packages with multiple logs, verify ID consistency
19. **Primary key enforcement** (Property 19): Generate duplicate keys, verify rejection
20. **Foreign key enforcement** (Property 20): Generate invalid foreign keys, verify rejection

### Integration Testing

Integration tests will verify end-to-end workflows:

1. **Complete package flow**: Arrival → Queue → Bin Assignment → Database Log
2. **Complete loading flow**: Packages → Backtracking → Truck Load → Database Log
3. **Rollback flow**: Load → Rollback → Verify State → Database Log
4. **Error recovery flow**: Simulate failures → Verify consistency → Verify logs

### Test Data Generation

For property-based testing, we will generate:
- **Packages**: Random sizes (1-100), destinations, tracking IDs, fragile bundle IDs
- **Bins**: Random capacities (10-200), location codes, IDs
- **Trucks**: Random capacities (100-1000), IDs
- **Operations**: Random sequences of enqueue, assign, load, rollback

Generators will ensure:
- Valid data ranges
- Realistic constraints (e.g., package size > 0)
- Edge cases included (empty, single item, maximum size)
