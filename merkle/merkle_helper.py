def largest_power_of_two_leq(x):
    # x must be > 0; otherwise the operation is undefined
    return 1 << (x.bit_length() - 1)


def complete_subtrees(start, end):
    """Decompose a continuous index range [start, end] into
    the largest possible left-aligned power-of-two subtrees.

    This is the standard decomposition used in Certificate Transparency
    for representing prefix Merkle subtrees.
    """
    res = []
    length = end - start + 1
    i = start

    while length > 0:
        if i == end:
            # Only one element remains; no i^end trick possible
            size = 1
        else:
            # Normal case: try the largest power-of-two block aligned via i^end
            size = largest_power_of_two_leq(i ^ end)
            if size > length:
                size = largest_power_of_two_leq(length)

        res.append((i, i + size - 1))
        i += size
        length -= size

    return res


def consistency_proof_ranges(n, m):
    """Return the exact subtree ranges required for a CT-style consistency proof.

    Args:
        n (int): Size of the old tree.
        m (int): Size of the new tree (m >= n).

    Returns:
        tuple:
            - old (list[tuple[int, int]]): Prefix subtrees covering [1, n]
            - added (list[tuple[int, int]]): Subtrees covering (n, m]

    Notes:
        The ranges follow the canonical left-full decomposition used in
        Certificate Transparency: each subtree is a maximal power-of-two block.
    """
    old = complete_subtrees(1, n)
    added = complete_subtrees(n + 1, m)
    return old, added
