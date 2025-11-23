"""
LogiMaster singleton controller for LogisTech warehouse orchestration system.
Central orchestrator managing all warehouse operations.
"""

from typing import Optional, List
from collections import deque
from datetime import datetime
from models import Package, StorageBin, Truck
from database.manager import DatabaseManager
from algorithms.backtracking_loader import backtrack_load_truck, build_fragile_bundles


class LogiMaster:
    """
    Singleton controller for warehouse orchestration.
    Manages bin inventory, conveyor queue, loading stack, and database operations.
    
    Attributes:
        bin_inventory: Sorted list of storage bins (sorted by capacity)
        conveyor_queue: FIFO queue for incoming packages
        loading_stack: LIFO stack for truck loading operations
        db_connection: Database manager instance
    """
    
    _instance: Optional['LogiMaster'] = None
    
    def __init__(self):
        """
        Private constructor. Use get_instance() to obtain singleton instance.
        """
        if LogiMaster._instance is not None:
            raise RuntimeError("Use get_instance() to get the singleton instance")
        
        self.bin_inventory: List[StorageBin] = []
        self.conveyor_queue: deque = deque()
        self.loading_stack: List[Package] = []
        self.db_connection: Optional[DatabaseManager] = None
    
    @classmethod
    def get_instance(cls) -> 'LogiMaster':
        """
        Get the singleton instance of LogiMaster.
        Creates instance if it doesn't exist.
        
        Returns:
            Singleton LogiMaster instance
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def initialize(self, db_path: str = ":memory:") -> None:
        """
        Initialize the LogiMaster system.
        Establishes database connection and loads bin configuration.
        
        Args:
            db_path: Path to database file (default: in-memory)
        """
        # Establish database connection
        self.db_connection = DatabaseManager(db_path)
        self.db_connection.connect()
        
        # Load bin configuration from database
        bin_configs = self.db_connection.load_bin_configuration()
        
        # Create StorageBin objects from configuration
        self.bin_inventory = []
        for config in bin_configs:
            bin = StorageBin(
                bin_id=config['bin_id'],
                capacity=config['capacity'],
                location_code=config['location_code']
            )
            # Set occupied status based on database status
            if config['status'] == 'occupied':
                bin.occupied = True
            self.bin_inventory.append(bin)
        
        # Sort bins by capacity for binary search
        self.bin_inventory.sort()
    
    def enqueue_package(self, package: Package) -> None:
        """
        Add a package to the conveyor queue.
        Packages are added to the end of the queue (FIFO).
        
        Args:
            package: Package to add to queue
        """
        self.conveyor_queue.append(package)
    
    def process_next_package(self) -> Optional[Package]:
        """
        Remove and return the next package from the conveyor queue.
        Packages are removed from the front of the queue (FIFO order).
        
        Returns:
            Next package in queue, or None if queue is empty
        """
        if self.conveyor_queue:
            return self.conveyor_queue.popleft()
        return None
    
    def binary_search_best_fit(self, package_size: float) -> Optional[StorageBin]:
        """
        Find the smallest available bin with capacity >= package size.
        Uses binary search for O(log N) complexity.
        Bins must be sorted by capacity.
        
        Args:
            package_size: Size of package to fit
            
        Returns:
            Smallest available bin that can fit the package, or None if no suitable bin exists
        """
        # Use binary search to find the leftmost bin with capacity >= package_size
        left, right = 0, len(self.bin_inventory) - 1
        first_suitable_idx = -1
        
        # Find the first bin with sufficient capacity
        while left <= right:
            mid = (left + right) // 2
            
            if self.bin_inventory[mid].capacity >= package_size:
                first_suitable_idx = mid
                right = mid - 1  # Look for earlier bins
            else:
                left = mid + 1
        
        # If no bin has sufficient capacity, return None
        if first_suitable_idx == -1:
            return None
        
        # Starting from the first bin with sufficient capacity,
        # find the first available bin (linear scan through bins with same/similar capacity)
        for i in range(first_suitable_idx, len(self.bin_inventory)):
            bin = self.bin_inventory[i]
            if bin.capacity >= package_size and not bin.occupied:
                return bin
        
        # No available bin found
        return None
    
    def assign_bin(self, package: Package) -> Optional[StorageBin]:
        """
        Assign a package to an optimal storage bin.
        Uses binary search to find the smallest available bin with sufficient capacity.
        Marks bin as occupied and logs assignment to database.
        
        Args:
            package: Package to assign to a bin
            
        Returns:
            Assigned StorageBin if successful, None if no suitable bin exists
        """
        # Find optimal bin using binary search
        bin = self.binary_search_best_fit(package.size)
        
        # Handle case when no suitable bin exists
        if bin is None:
            return None
        
        # Mark bin as occupied and assign package
        bin.occupy_space(package.size)
        bin.current_package = package
        
        # Log assignment to database
        if self.db_connection:
            try:
                self.db_connection.log_bin_assignment(
                    tracking_id=package.tracking_id,
                    bin_id=bin.bin_id,
                    timestamp=datetime.now(),
                    status='assigned'
                )
            except Exception as e:
                # Rollback bin state if logging fails
                bin.free_space(package.size)
                raise e
        
        return bin
    
    def load_truck(self, truck: Truck, packages: List[Package]) -> List[Package]:
        """
        Load packages onto a truck using backtracking algorithm.
        Optimizes package loading while respecting capacity and fragile bundle constraints.
        Updates loading stack and logs all loaded packages to database.
        
        Args:
            truck: Truck to load packages into
            packages: List of packages to consider for loading
            
        Returns:
            List of packages successfully loaded onto the truck
        """
        # Build fragile bundle mapping
        fragile_bundles = build_fragile_bundles(packages)
        
        # Track packages loaded during this operation
        loaded_packages: List[Package] = []
        
        # Use backtracking algorithm to find optimal package combination
        backtrack_load_truck(truck, packages, 0, loaded_packages, fragile_bundles)
        
        # Update loading stack with loaded packages
        for package in loaded_packages:
            self.loading_stack.append(package)
        
        # Log all loaded packages to database
        if self.db_connection:
            for package in loaded_packages:
                try:
                    self.db_connection.log_truck_loading(
                        tracking_id=package.tracking_id,
                        truck_id=truck.truck_id,
                        timestamp=datetime.now(),
                        status='loaded'
                    )
                except Exception as e:
                    # If logging fails, we should handle it gracefully
                    # In production, might want to rollback the entire operation
                    print(f"Warning: Failed to log package {package.tracking_id}: {e}")
        
        return loaded_packages
    
    def rollback_load(self, truck: Truck, n: int) -> List[Package]:
        """
        Remove last N packages from loading stack in LIFO order.
        Updates truck state and logs rollback operations to database.
        
        Args:
            truck: Truck to remove packages from
            n: Number of packages to remove
            
        Returns:
            List of packages that were removed (in order they were removed)
        """
        # Handle edge cases
        if n <= 0:
            return []
        
        if not self.loading_stack:
            return []
        
        # Determine actual number of packages to remove
        # (handle case where N > stack size)
        num_to_remove = min(n, len(self.loading_stack))
        
        removed_packages: List[Package] = []
        
        # Remove packages in LIFO order
        for _ in range(num_to_remove):
            # Pop from loading stack
            package = self.loading_stack.pop()
            
            # Remove from truck
            truck.remove_package(package)
            
            # Add to removed list
            removed_packages.append(package)
            
            # Log rollback operation to database
            if self.db_connection:
                try:
                    self.db_connection.log_rollback(
                        tracking_id=package.tracking_id,
                        timestamp=datetime.now(),
                        status='rolled_back'
                    )
                except Exception as e:
                    # If logging fails, we should handle it gracefully
                    # In production, might want to rollback the entire operation
                    print(f"Warning: Failed to log rollback for package {package.tracking_id}: {e}")
        
        return removed_packages
    
    def query_package_history(self, tracking_id: str) -> List[dict]:
        """
        Query all log entries for a specific package tracking ID.
        Verifies tracking ID consistency across all records.
        
        Args:
            tracking_id: Package tracking identifier to query
            
        Returns:
            List of log entry dictionaries for the tracking ID, ordered by timestamp
            
        Raises:
            RuntimeError: If database connection not established
            ValueError: If tracking ID inconsistency detected in records
        """
        if not self.db_connection:
            raise RuntimeError("Database connection not established")
        
        return self.db_connection.query_package_history(tracking_id)
    
    @classmethod
    def reset_instance(cls) -> None:
        """
        Reset the singleton instance.
        Used primarily for testing purposes.
        """
        if cls._instance and cls._instance.db_connection:
            cls._instance.db_connection.close()
        cls._instance = None
