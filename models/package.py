"""
Package data class for LogisTech warehouse orchestration system.
Represents an item to be stored and shipped with unique tracking.
"""

import uuid
from dataclasses import dataclass
from typing import Optional


@dataclass
class Package:
    """
    Represents a package with tracking, size, destination, and optional fragile bundle.
    
    Attributes:
        tracking_id: Unique tracking identifier
        size: Package size/volume
        destination: Delivery destination
        fragile_bundle_id: Optional identifier for fragile bundle grouping
    """
    tracking_id: str
    size: float
    destination: str
    fragile_bundle_id: Optional[str] = None
    
    @staticmethod
    def generate_tracking_id() -> str:
        """
        Generate a unique tracking identifier.
        Uses UUID4 to ensure uniqueness across all packages.
        
        Returns:
            Unique tracking ID string
        """
        return f"PKG-{uuid.uuid4().hex[:12].upper()}"
    
    @classmethod
    def create(cls, size: float, destination: str, 
               fragile_bundle_id: Optional[str] = None) -> 'Package':
        """
        Create a new package with auto-generated tracking ID.
        
        Args:
            size: Package size/volume
            destination: Delivery destination
            fragile_bundle_id: Optional fragile bundle identifier
            
        Returns:
            New Package instance with unique tracking ID
        """
        tracking_id = cls.generate_tracking_id()
        return cls(tracking_id, size, destination, fragile_bundle_id)
