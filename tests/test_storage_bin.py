"""
Property-based tests for StorageBin class.
Tests bin comparison operators and space management.
"""

import pytest
from hypothesis import given, strategies as st
from models import StorageBin, Package


# Feature: warehouse-orchestration, Property 16: Bin comparison by capacity
# Validates: Requirements 7.4
@given(
    st.floats(min_value=1.0, max_value=1000.0),
    st.floats(min_value=1.0, max_value=1000.0)
)
def test_bin_comparison_by_capacity(capacity_a, capacity_b):
    """
    Property 16: Bin comparison by capacity
    For any two storage bins A and B, A < B should be true if and only if 
    A's capacity is less than B's capacity.
    """
    bin_a = StorageBin("BIN-A", capacity_a, "LOC-A")
    bin_b = StorageBin("BIN-B", capacity_b, "LOC-B")
    
    # Test less than operator
    if capacity_a < capacity_b:
        assert bin_a < bin_b, f"Expected {bin_a} < {bin_b}"
        assert not (bin_b < bin_a), f"Expected not ({bin_b} < {bin_a})"
    elif capacity_a > capacity_b:
        assert bin_b < bin_a, f"Expected {bin_b} < {bin_a}"
        assert not (bin_a < bin_b), f"Expected not ({bin_a} < {bin_b})"
    else:  # capacity_a == capacity_b
        assert not (bin_a < bin_b), f"Expected not ({bin_a} < {bin_b})"
        assert not (bin_b < bin_a), f"Expected not ({bin_b} < {bin_a})"
    
    # Test equality operator
    if capacity_a == capacity_b:
        assert bin_a == bin_b, f"Expected {bin_a} == {bin_b}"
    else:
        assert bin_a != bin_b, f"Expected {bin_a} != {bin_b}"
    
    # Test less than or equal operator
    if capacity_a <= capacity_b:
        assert bin_a <= bin_b, f"Expected {bin_a} <= {bin_b}"
    else:
        assert not (bin_a <= bin_b), f"Expected not ({bin_a} <= {bin_b})"


def test_bin_space_management():
    """Unit test: Verify bin space occupation and freeing."""
    bin1 = StorageBin("BIN001", 50.0, "A1")
    
    # Initially available
    assert bin1.get_available_capacity() == 50.0
    assert not bin1.occupied
    
    # Occupy space
    assert bin1.occupy_space(30.0) == True
    assert bin1.occupied
    assert bin1.get_available_capacity() == 0.0
    
    # Cannot occupy when already occupied
    assert bin1.occupy_space(10.0) == False
    
    # Free space
    bin1.free_space(30.0)
    assert not bin1.occupied
    assert bin1.get_available_capacity() == 50.0


def test_bin_oversized_package():
    """Unit test: Verify bin rejects oversized packages."""
    bin1 = StorageBin("BIN001", 50.0, "A1")
    
    # Package larger than capacity
    assert bin1.occupy_space(60.0) == False
    assert not bin1.occupied
    assert bin1.get_available_capacity() == 50.0


def test_bin_sorting():
    """Unit test: Verify bins can be sorted by capacity."""
    bins = [
        StorageBin("BIN003", 75.0, "C1"),
        StorageBin("BIN001", 25.0, "A1"),
        StorageBin("BIN002", 50.0, "B1"),
    ]
    
    sorted_bins = sorted(bins)
    
    assert sorted_bins[0].capacity == 25.0
    assert sorted_bins[1].capacity == 50.0
    assert sorted_bins[2].capacity == 75.0
