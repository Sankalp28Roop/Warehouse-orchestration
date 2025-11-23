"""
Abstract base class for storage units in LogisTech warehouse orchestration system.
Defines interface for entities that store packages (bins, trucks, etc.).
"""

from abc import ABC, abstractmethod


class StorageUnit(ABC):
    """
    Abstract base class for storage units.
    Defines interface for space management operations.
    """
    
    @abstractmethod
    def occupy_space(self, amount: float) -> bool:
        """
        Occupy space in the storage unit.
        
        Args:
            amount: Amount of space to occupy
            
        Returns:
            True if space was successfully occupied, False otherwise
        """
        pass
    
    @abstractmethod
    def free_space(self, amount: float) -> None:
        """
        Free space in the storage unit.
        
        Args:
            amount: Amount of space to free
        """
        pass
    
    @abstractmethod
    def get_available_capacity(self) -> float:
        """
        Get available capacity in the storage unit.
        
        Returns:
            Available capacity
        """
        pass
    
    @abstractmethod
    def get_total_capacity(self) -> float:
        """
        Get total capacity of the storage unit.
        
        Returns:
            Total capacity
        """
        pass
