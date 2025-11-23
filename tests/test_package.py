"""
Property-based tests for Package data class.
Tests tracking ID uniqueness and package creation.
"""

import pytest
from hypothesis import given, strategies as st
from models import Package


# Feature: warehouse-orchestration, Property 17: Tracking ID uniqueness
# Validates: Requirements 8.1
@given(st.lists(st.tuples(
    st.floats(min_value=0.1, max_value=1000.0),
    st.text(min_size=1, max_size=50),
    st.one_of(st.none(), st.text(min_size=1, max_size=20))
), min_size=2, max_size=100))
def test_tracking_id_uniqueness(package_specs):
    """
    Property 17: Tracking ID uniqueness
    For any two distinct packages created by the system, their tracking IDs should be different.
    """
    packages = [Package.create(size, dest, bundle_id) 
                for size, dest, bundle_id in package_specs]
    
    tracking_ids = [pkg.tracking_id for pkg in packages]
    
    # All tracking IDs should be unique
    assert len(tracking_ids) == len(set(tracking_ids)), \
        "Tracking IDs must be unique across all packages"


def test_package_creation():
    """Unit test: Verify package creation with auto-generated tracking ID."""
    pkg = Package.create(10.5, "New York")
    
    assert pkg.tracking_id.startswith("PKG-")
    assert pkg.size == 10.5
    assert pkg.destination == "New York"
    assert pkg.fragile_bundle_id is None


def test_package_with_fragile_bundle():
    """Unit test: Verify package creation with fragile bundle ID."""
    pkg = Package.create(25.0, "Boston", fragile_bundle_id="BUNDLE-001")
    
    assert pkg.tracking_id.startswith("PKG-")
    assert pkg.size == 25.0
    assert pkg.destination == "Boston"
    assert pkg.fragile_bundle_id == "BUNDLE-001"


def test_manual_tracking_id():
    """Unit test: Verify package creation with manual tracking ID."""
    pkg = Package("MANUAL-123", 15.0, "Chicago")
    
    assert pkg.tracking_id == "MANUAL-123"
    assert pkg.size == 15.0
    assert pkg.destination == "Chicago"
