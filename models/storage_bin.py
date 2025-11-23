"""
StorageBin class for LogisTech warehouse orchestration system.
Represents a physical warehouse storage location with capacity management.
"""

from typing import Optional
from models.storage_unit import StorageUnit
from models.package import Package


class StorageBin(StorageUnit):
    """
    Represents a physical warehouse storage location.
    Inherits from StorageUnit and implements space management.
    
    Attributes:
        bin_id: Unique identifier
        capacity: Maximum storage capacity
        location_code: Physical location in warehouse
        occupied: Whether bin is currently occupied
        current_package: Package currently stored (if any)
    """
    
    def __init__(self, bin_id: str, capacity: float, location_code: str):
        """
        Initialize a storage bin.
        
        Args:
            bin_id: Unique identifier
            capacity: Maximum storage capacity
            location_code: Physical location in warehouse
        """
        self.bin_id = bin_id
        self.capacity = capacity
        self.location_code = location_code
        self.occupied = False
        self.current_package: Optional[Package] = None
    
    def occupy_space(self, amount: float) -> bool:
        """
        Occupy space in the bin if capacity is sufficient.
        
        Args:
            amount: Amount of space to occupy
            
        Returns:
            True if space was successfully occupied, False otherwise
        """
        if not self.occupied and amount <= self.capacity:
            self.occupied = True
            return True
        return False
    
    def free_space(self, amount: float) -> None:
        """
        Free space in the bin.
        
        Args:
            amount: Amount of space to free (not used for bins, but required by interface)
        """
        self.occupied = False
        self.current_package = None
    
    def get_available_capacity(self) -> float:
        """
        Get available capacity in the bin.
        
        Returns:
            Capacity if unoccupied, 0 otherwise
        """
        return self.capacity if not self.occupied else 0.0
    
    def get_total_capacity(self) -> float:
        """
        Get total capacity of the bin.
        
        Returns:
            Total capacity
        """
        return self.capacity
    
    def __lt__(self, other: 'StorageBin') -> bool:
        """
        Less than comparison for sorting by capacity.
        
        Args:
            other: Another StorageBin to compare
            
        Returns:
            True if this bin's capacity is less than other's capacity
        """
        return self.capacity < other.capacity
    
    def __eq__(self, other: object) -> bool:
        """
        Equality comparison.
        
        Args:
            other: Another object to compare
            
        Returns:
            True if capacities are equal
        """
        if not isinstance(other, StorageBin):
            return NotImplemented
        return self.capacity == other.capacity
    
    def __le__(self, other: 'StorageBin') -> bool:
        """
        Less than or equal comparison for sorting by capacity.
        
        Args:
            other: Another StorageBin to compare
            
        Returns:
            True if this bin's capacity is less than or equal to other's capacity
        """
        return self.capacity <= other.capacity
    
    def __repr__(self) -> str:
        """String representation of the bin."""
        status = "occupied" if self.occupied else "available"
        return f"StorageBin(id={self.bin_id}, capacity={self.capacity}, location={self.location_code}, status={status})"
