"""Allocate integer cents by saved passenger metres using largest remainders."""


def allocate_cents(amount: int, usage: list[tuple[int, int]]) -> dict[int, int]:
    if type(amount) is not int or not 0 < amount <= 2147483647:
        raise ValueError("Amount must be positive integer cents within the supported range")
    if not usage or len({user for user, _ in usage}) != len(usage):
        raise ValueError("Each passenger must appear exactly once")
    if any(type(d) is not int or d <= 0 for _, d in usage):
        raise ValueError("Each passenger must have positive integer metres")
    total = sum(distance for _, distance in usage)
    parts = [(user, *divmod(amount * distance, total)) for user, distance in usage]
    shares = {user: quotient for user, quotient, _ in sorted(parts)}
    remaining = amount - sum(shares.values())
    for user, _, _ in sorted(parts, key=lambda part: (-part[2], part[0]))[:remaining]:
        shares[user] += 1
    return shares
