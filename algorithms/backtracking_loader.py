"""
Backtracking algorithm for truck loading optimization.
Finds valid package combinations that maximize truck utilization while respecting constraints.
"""

from typing import List, Dict, Optional
from models import Package, Truck


def backtrack_load_truck(
    truck: Truck,
    packages: List[Package],
    index: int,
    current_load: List[Package],
    fragile_bundles: Dict[str, List[Package]]
) -> bool:
    """
    Recursively try package combinations to maximize truck load.
    Ensures fragile bundles are kept together (all-or-nothing loading).
    
    Args:
        truck: Truck to load packages into
        packages: List of available packages to consider
        index: Current index in packages list
        current_load: List of packages currently loaded (accumulator)
        fragile_bundles: Dictionary mapping fragile_bundle_id to list of packages in that bundle
        
    Returns:
        True if a valid loading configuration was found, False otherwise
    """
    # Base case: all packages have been considered
    if index >= len(packages):
        return True
    
    package = packages[index]
    
    # Skip if package is already loaded (part of a fragile bundle loaded earlier)
    if package in current_load:
        return backtrack_load_truck(truck, packages, index + 1, current_load, fragile_bundles)
    
    # Try including this package
    if truck.can_fit(package):
        # Check fragile bundle constraint
        if package.fragile_bundle_id:
            bundle = fragile_bundles.get(package.fragile_bundle_id, [package])
            
            # Calculate total size of unloaded packages in the bundle
            unloaded_bundle_packages = [p for p in bundle if p not in current_load]
            total_bundle_size = sum(p.size for p in unloaded_bundle_packages)
            
            # Check if the entire bundle can fit together
            if truck.get_available_capacity() >= total_bundle_size:
                # Load entire bundle
                for p in unloaded_bundle_packages:
                    truck.add_package(p)
                    current_load.append(p)
                
                # Continue with next package after the bundle
                if backtrack_load_truck(truck, packages, index + 1, current_load, fragile_bundles):
                    return True
                
                # Backtrack: remove bundle
                for p in unloaded_bundle_packages:
                    truck.remove_package(p)
                    current_load.remove(p)
        else:
            # Non-fragile package - try adding it
            truck.add_package(package)
            current_load.append(package)
            
            if backtrack_load_truck(truck, packages, index + 1, current_load, fragile_bundles):
                return True
            
            # Backtrack: remove package
            truck.remove_package(package)
            current_load.remove(package)
    
    # Try excluding this package
    return backtrack_load_truck(truck, packages, index + 1, current_load, fragile_bundles)


def build_fragile_bundles(packages: List[Package]) -> Dict[str, List[Package]]:
    """
    Build a dictionary mapping fragile bundle IDs to their packages.
    
    Args:
        packages: List of packages to process
        
    Returns:
        Dictionary mapping fragile_bundle_id to list of packages in that bundle
    """
    bundles: Dict[str, List[Package]] = {}
    
    for package in packages:
        if package.fragile_bundle_id:
            if package.fragile_bundle_id not in bundles:
                bundles[package.fragile_bundle_id] = []
            bundles[package.fragile_bundle_id].append(package)
    
    return bundles
