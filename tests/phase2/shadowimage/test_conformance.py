"""ShadowImage Conformance Tests: Differential & Pair Table Calculations.

Validates exact mathematical formulas from MK-98RD9021-16 p. 12-13.
"""

from vsp5600.domain.replication.shadowimage import ShadowImageEngine


def test_diff_tables_formula_10gb():
    """10 GB = 10,485,760 KB / 256 = 40,960 slots / 20,448 = 2.003 -> 3 diff tables, 1 pair table."""
    capacity = 10 * 1024 * 1024 * 1024
    diff_tables, pair_tables = ShadowImageEngine.calculate_differential_tables(capacity)
    assert diff_tables == 3
    assert pair_tables == 1


def test_diff_tables_formula_1tb():
    """1 TB = 1,073,741,824 KB / 256 = 4,194,304 slots / 20,448 = 205.12 -> 206 diff tables, 6 pair tables."""
    capacity = 1024 * 1024 * 1024 * 1024
    diff_tables, pair_tables = ShadowImageEngine.calculate_differential_tables(capacity)
    assert diff_tables == 206
    assert pair_tables == 6


def test_diff_tables_formula_4tb_hierarchy_memory_boundary():
    """4 TB boundary (p. 12, 116)."""
    capacity = 4 * 1024 * 1024 * 1024 * 1024
    diff_tables, pair_tables = ShadowImageEngine.calculate_differential_tables(capacity)
    assert diff_tables == 821
    assert pair_tables == 23
