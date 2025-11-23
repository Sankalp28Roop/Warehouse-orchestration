# Implementation Plan

- [x] 1. Set up project structure and database schema
  - Create directory structure for models, algorithms, database, and tests
  - Define database schema with BinConfiguration and ShipmentLogs tables
  - Implement schema creation with primary key and foreign key constraints
  - Set up Python project with dependencies (sqlite3/PostgreSQL, Hypothesis for property testing)
  - _Requirements: 9.1, 9.2, 9.3, 9.4_

- [x] 2. Implement core data models
- [x] 2.1 Create Package data class
  - Implement Package with tracking_id, size, destination, and fragile_bundle_id attributes
  - Implement unique tracking ID generation
  - _Requirements: 8.1, 8.2_

- [x] 2.2 Write property test for tracking ID uniqueness
  - **Property 17: Tracking ID uniqueness**
  - **Validates: Requirements 8.1**

- [x] 2.3 Create abstract StorageUnit base class
  - Define abstract methods: occupy_space, free_space, get_available_capacity, get_total_capacity
  - _Requirements: 7.1_

- [x] 2.4 Implement StorageBin class
  - Inherit from StorageUnit
  - Implement bin_id, capacity, location_code, occupied, current_package attributes
  - Implement space management methods
  - Implement comparison operators (__lt__, __eq__, __le__) for sorting by capacity
  - _Requirements: 7.2, 7.4_

- [x] 2.5 Write property test for bin comparison
  - **Property 16: Bin comparison by capacity**
  - **Validates: Requirements 7.4**

- [x] 2.6 Implement Truck class
  - Inherit from StorageUnit
  - Implement truck_id, max_capacity, current_load, packages attributes
  - Implement can_fit, add_package, remove_package methods
  - Implement space management methods
  - _Requirements: 7.3, 7.5_

- [x] 3. Implement database manager
- [x] 3.1 Create DatabaseManager class
  - Implement database connection with error handling
  - Implement load_bin_configuration method
  - Implement logging methods: log_bin_assignment, log_truck_loading, log_rollback
  - Implement execute_with_retry for error recovery
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [x] 3.2 Write property test for database error consistency
  - **Property 15: Database error handling consistency**
  - **Validates: Requirements 6.4**

- [x] 3.3 Write property test for primary key enforcement
  - **Property 19: Primary key constraint enforcement**
  - **Validates: Requirements 9.3**

- [x] 3.4 Write property test for foreign key enforcement
  - **Property 20: Foreign key constraint enforcement**
  - **Validates: Requirements 9.4**

- [x] 4. Implement LogiMaster singleton controller
- [x] 4.1 Create LogiMaster singleton class
  - Implement singleton pattern with _instance class variable and get_instance method
  - Implement attributes: bin_inventory, conveyor_queue, loading_stack, db_connection
  - Implement initialize method to establish database connection and load bins
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 4.2 Write property test for singleton uniqueness
  - **Property 1: Singleton instance uniqueness**
  - **Validates: Requirements 1.1**

- [x] 4.3 Implement queue operations
  - Implement enqueue_package method to add packages to conveyor queue
  - Implement process_next_package method to remove from queue in FIFO order
  - _Requirements: 3.1, 3.2, 3.3_

- [x] 4.4 Write property test for FIFO queue ordering
  - **Property 7: FIFO queue ordering**
  - **Validates: Requirements 3.2, 3.3**

- [-] 5. Implement binary search bin allocation algorithm
- [x] 5.1 Create binary search best-fit function
  - Implement binary_search_best_fit to find smallest available bin with sufficient capacity
  - Ensure O(log N) complexity
  - _Requirements: 2.1, 2.5_

- [x] 5.2 Implement assign_bin method in LogiMaster
  - Use binary search to find optimal bin
  - Mark bin as occupied and assign package
  - Log assignment to database
  - Handle case when no suitable bin exists
  - _Requirements: 2.1, 2.2, 2.3, 2.4_

- [x] 5.3 Write property test for best-fit allocation
  - **Property 3: Best-fit bin allocation**
  - **Validates: Requirements 2.1**

- [x] 5.4 Write property test for bin occupation
  - **Property 4: Bin occupation after assignment**
  - **Validates: Requirements 2.2**

- [x] 5.5 Write property test for assignment logging
  - **Property 5: Database logging for bin assignments**
  - **Validates: Requirements 2.3**

- [x] 5.6 Write property test for oversized package rejection
  - **Property 6: Oversized package rejection**
  - **Validates: Requirements 2.4**

- [x] 5.7 Write property test for bin inventory sorted invariant
  - **Property 2: Bin inventory sorted invariant**
  - **Validates: Requirements 1.3**

- [x] 6. Implement backtracking truck loading algorithm
- [x] 6.1 Create backtracking loader function
  - Implement recursive backtracking to find valid package combinations
  - Handle fragile bundle constraints (all-or-nothing loading)
  - Ensure capacity constraints are respected
  - _Requirements: 4.1, 4.3, 4.4_

- [x] 6.2 Implement load_truck method in LogiMaster
  - Use backtracking algorithm to optimize package loading
  - Update loading stack as packages are added
  - Maintain consistency between stack and truck state
  - Log all loaded packages to database
  - _Requirements: 4.1, 4.2, 4.5_

- [x] 6.3 Write property test for truck capacity constraint
  - **Property 8: Truck capacity constraint**
  - **Validates: Requirements 4.1**

- [x] 6.4 Write property test for loading stack and truck consistency
  - **Property 9: Loading stack and truck consistency**
  - **Validates: Requirements 4.2**

- [x] 6.5 Write property test for fragile bundle atomicity
  - **Property 10: Fragile bundle atomicity**
  - **Validates: Requirements 4.4**

- [x] 6.6 Write property test for loading logging
  - **Property 11: Database logging for truck loading**
  - **Validates: Requirements 4.5**

- [x] 7. Implement rollback operations
- [x] 7.1 Implement rollback_load method in LogiMaster
  - Remove last N packages from loading stack in LIFO order
  - Update truck state to restore previous load
  - Log rollback operations to database
  - Handle edge cases (N > stack size, empty stack)
  - Maintain consistency between stack and truck
  - _Requirements: 5.1, 5.2, 5.3, 5.4_

- [x] 7.2 Write property test for LIFO rollback ordering
  - **Property 12: LIFO rollback ordering**
  - **Validates: Requirements 5.1**

- [x] 7.3 Write property test for rollback consistency
  - **Property 13: Rollback consistency invariant**
  - **Validates: Requirements 5.2, 5.4**

- [x] 7.4 Write property test for rollback logging
  - **Property 14: Database logging for rollbacks**
  - **Validates: Requirements 5.3**

- [x] 8. Implement tracking ID consistency
- [x] 8.1 Add query method for package history
  - Implement method to query all log entries for a tracking ID
  - Verify tracking ID consistency across all records
  - _Requirements: 8.3, 8.4_

- [x] 8.2 Write property test for tracking ID consistency
  - **Property 18: Tracking ID consistency across logs**
  - **Validates: Requirements 8.3, 8.4**

- [x] 9. Create integration tests and example usage
- [x] 9.1 Write integration test for complete package flow
  - Test: Package arrival → Queue → Bin assignment → Database log
  - Verify end-to-end workflow with multiple packages
  - _Requirements: 1.1, 2.1, 2.2, 2.3, 3.1, 3.2_

- [x] 9.2 Write integration test for complete loading flow
  - Test: Packages → Backtracking → Truck load → Database log
  - Verify end-to-end loading with capacity constraints
  - _Requirements: 4.1, 4.2, 4.5_

- [x] 9.3 Write integration test for rollback flow
  - Test: Load packages → Rollback → Verify state → Database log
  - Verify state consistency after rollback
  - _Requirements: 5.1, 5.2, 5.3, 5.4_

- [x] 9.4 Create example usage script
  - Demonstrate system initialization
  - Show package processing workflow
  - Show truck loading workflow
  - Show rollback operations
  - _Requirements: All_

- [x] 10. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
