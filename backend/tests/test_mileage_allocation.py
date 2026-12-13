"""Pure arithmetic invariants, independent of a database or route planner."""

from itertools import permutations

import pytest

from app.carpool.allocation import allocate_cents


def test_standard_mileage_example():
    assert allocate_cents(3000, [(1, 10000), (2, 6000), (3, 4000)]) == {
        1: 1500,
        2: 900,
        3: 600,
    }


def test_ties_and_input_order():
    for usage in permutations([(3, 1), (1, 1), (2, 1)]):
        assert allocate_cents(100, list(usage)) == {1: 34, 2: 33, 3: 33}
        assert allocate_cents(1, list(usage)) == {1: 1, 2: 0, 3: 0}


def test_conservation_and_quota_with_large_integer_products():
    usage = [(1, 2147483647), (2, 2147483646), (3, 7)]
    for amount in [1, 2, 101, 3001, 2147483647]:
        shares = allocate_cents(amount, usage)
        total = sum(d for _, d in usage)
        assert sum(shares.values()) == amount
        for user, distance in usage:
            quotient, remainder = divmod(amount * distance, total)
            assert quotient <= shares[user] <= quotient + bool(remainder)


@pytest.mark.parametrize(
    "amount,usage",
    [
        (0, [(1, 1)]),
        (-1, [(1, 1)]),
        (True, [(1, 1)]),
        (1.5, [(1, 1)]),
        (2147483648, [(1, 1)]),
        (1, []),
        (1, [(1, 0)]),
        (1, [(1, -1)]),
        (1, [(1, 1.5)]),
        (1, [(1, True)]),
        (1, [(1, 1), (1, 2)]),
    ],
)
def test_invalid_allocation(amount, usage):
    with pytest.raises(ValueError):
        allocate_cents(amount, usage)
