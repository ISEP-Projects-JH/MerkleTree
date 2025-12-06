import hashlib

def verify_inclusion_proof(leaf_hash, proof, expected_root, hash_fn=hashlib.sha256):
    """Verify a PerfectTree inclusion proof.

    Args:
        leaf_hash (bytes): Hash of the leaf node.
        proof (list[tuple[bytes, str]]): Inclusion proof from leaf to root.
            Each element is a tuple ``(sibling_hash, direction)``, where
            ``direction`` is either ``"left"`` or ``"right"``.
        expected_root (bytes): Expected Merkle root hash.
        hash_fn (callable): Hash function that returns a hashlib object.

    Returns:
        bool: ``True`` if proof is valid and reconstructs the expected root,
        otherwise ``False``.
    """
    h = leaf_hash

    for sib_hash, direction in proof:
        if direction == "left":
            # H(01 || sib || h)
            h = hash_fn(b"\x01" + sib_hash + h).digest()
        else:
            # H(01 || h || sib)
            h = hash_fn(b"\x01" + h + sib_hash).digest()

    return h == expected_root

def is_power_of_two(x):
    """Check whether a number is a power of two.

    Args:
        x (int): Integer to test.

    Returns:
        bool: ``True`` if ``x`` is a power of two, otherwise ``False``.
    """
    return x > 0 and (x & (x - 1)) == 0

def _combine(left, right, hash_fn):
    """Combine two child hashes into a parent hash.

    Args:
        left (bytes): Left child hash.
        right (bytes): Right child hash.
        hash_fn (callable): Hash function constructor.

    Returns:
        bytes: Combined parent hash.
    """
    return hash_fn(b"\x01" + left + right).digest()

def _reconstruct_root_by_blocks(blocks, total_size, hash_fn):
    """Reconstruct PerfectTree root from disjoint hash blocks.

    Blocks follow PerfectTree's consistency rule:
    The algorithm merges blocks in rounds of sizes 1,2,4,8,... scanning left
    to right within each round. Two blocks merge only if:
    - They are adjacent.
    - Their span matches the current merge round size.

    Args:
        blocks (list[tuple[int, int, bytes]]):
            A list of blocks in the form ``(begin, end, hash)``.
        total_size (int): Total number of leaves expected in the final tree.
        hash_fn (callable): Hash function constructor.

    Returns:
        bytes | None: Reconstructed root hash if blocks fully merge;
        otherwise ``None``.
    """

    blks = [(b,e,h) for (b,e,h) in blocks]

    max_k = total_size.bit_length()

    for k in range(max_k):
        size = 1 << k

        i = 0
        while i < len(blks) - 1:
            b1, e1, h1 = blks[i]
            b2, e2, h2 = blks[i+1]

            # Blocks must be adjacent to be merged
            if e1 + 1 != b2:
                i += 1
                continue

            # The block size must match the current merge-round size
            if (e1 - b1 + 1) != size:
                i += 1
                continue

            # Merge the two blocks
            new_hash = _combine(h1, h2, hash_fn)
            blks[i] = (b1, e2, new_hash)
            del blks[i+1]
            # Do not increment i, as the merged block may merge further to the right

        # Next round: size *= 2

    if len(blks) != 1:
        return None

    return blks[0][2]


# ============================================================
# Public verify_consistency_proof API
# ============================================================

def verify_consistency_proof(
    old_size,
    new_size,
    proof,                # [(begin,end,hash)]
    expected_old_root,
    expected_new_root,
    hash_fn=hashlib.sha256
):
    """Verify a PerfectTree consistency proof.

    The consistency proof ensures that a tree of size ``old_size`` is a prefix
    of a larger tree of size ``new_size``. This function reconstructs the old
    root and new root from the provided proof blocks.

    Args:
        old_size (int): Size of the earlier tree.
        new_size (int): Size of the later tree.
        proof (list[tuple[int, int, bytes]]): Consistency proof blocks in the
            form ``(begin, end, hash)``.
        expected_old_root (bytes): Expected root of the old tree.
        expected_new_root (bytes): Expected root of the new tree.
        hash_fn (callable): Hash function constructor.

    Returns:
        bool: ``True`` if both old and new roots match expectations,
        otherwise ``False``.
    """
    # step 1: split
    old_parts = [(b,e,h) for (b,e,h) in proof if e <= old_size]

    # step 2: compute old root
    old_root = _reconstruct_root_by_blocks(old_parts, old_size, hash_fn)
    if old_root != expected_old_root:
        return False

    # step 3: compute new root
    new_root = _reconstruct_root_by_blocks(
        proof,
        new_size,
        hash_fn
    )

    return new_root == expected_new_root
