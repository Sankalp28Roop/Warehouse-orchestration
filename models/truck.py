"""
Truck class for LogisTech warehouse orchestration system.
Represents a delivery vehicle with loading capacity management.
"""

from typing import List
from models.storage_unit import StorageUnit
from models.package import Package


class Truck(StorageUnit):
    """
    Represents a delivery vehicle with loading capacity.
    Inherits from StorageUnit and implements space management.
    
    Attributes:
        truck_id: Unique identifier
        max_capacity: Maximum loading capacity
        current_load: Current total load
        packages: List of loaded packages
    """
    
    def __init__(self, truck_id: str, max_capacity: float):
        """
        Initialize a truck.
        
        Args:
            truck_id: Unique identifier
            max_capacity: Maximum loading capacity
        """
        self.truck_id = truck_id
        self.max_capacity = max_capacity
        self.current_load = 0.0
        self.packages: List[Package] = []
    
    def can_fit(self, package: Package) -> bool:
        """
        Check if a package fits in remaining capacity.
        
        Args:
            package: Package to check
            
        Returns:
            True if package fits, False otherwise
        """
        return (self.current_load + package.size) <= self.max_capacity
    
    def add_package(self, package: Package) -> bool:
        """
        Add a package to the truck if it fits.
        
        Args:
            package: Package to add
            
        Returns:
            True if package was added, False otherwise
        """
        if self.can_fit(package):
            self.packages.append(package)
            self.current_load += package.size
            return True
        return False
    
    def remove_package(self, package: Package) -> bool:
        """
        Remove a package from the truck.
        
        Args:
            package: Package to remove
            
        Returns:
            True if package was removed, False if not found
        """
        if package in self.packages:
            self.packages.remove(package)
            self.current_load -= package.size
            return True
        return False
    
    def occupy_space(self, amount: float) -> bool:
        """
        Occupy space in the truck if within capacity.
        
        Args:
            amount: Amount of space to occupy
            
        Returns:
            True if space was successfully occupied, False otherwise
        """
        if (self.current_load + amount) <= self.max_capacity:
            self.current_load += amount
            return True
        return False
    
    def free_space(self, amount: float) -> None:
        """
        Free space in the truck.
        
        Args:
            amount: Amount of space to free
        """
        self.current_load = max(0.0, self.current_load - amount)
    
    def get_available_capacity(self) -> float:
        """
        Get remaining capacity in the truck.
        
        Returns:
            Remaining capacity
        """
        return self.max_capacity - self.current_load
    
    def get_total_capacity(self) -> float:
        """
        Get total capacity of the truck.
        
        Returns:
            Maximum capacity
        """
        return self.max_capacity
    
    def __repr__(self) -> str:
        """String representation of the truck."""
        return f"Truck(id={self.truck_id}, load={self.current_load}/{self.max_capacity}, packages={len(self.packages)})"
