import hashlib
from .perfect_tree import PerfectTree
from .merkle_helper import consistency_proof_ranges


class MerkleTree:
    """High-level Merkle tree wrapper built on top of PerfectTree.

    This class exposes a Merkle-tree API using RFC6962 hashing rules
    (leaf prefix 0x00, internal node prefix 0x01), while delegating
    structural storage and incremental updates to :class:`PerfectTree`.

    PerfectTree is not a traditional balanced tree; it is a **left-full**
    Merkle tree that grows deterministically as new leaves are appended.
    This structure allows efficient incremental updates and precise
    prefix-based consistency proofs (as used in Certificate Transparency).

    Attributes:
        hash_fn (callable): Hash function constructor returning a hashlib object.
        tree (PerfectTree): Underlying incremental left-full Merkle structure.
    """

    def __init__(self, hash_fn=hashlib.sha256):
        """Initialize a MerkleTree instance.

        Args:
            hash_fn (callable): Hash function used for leaves and internal nodes.
        """
        self.hash_fn = hash_fn
        self.tree = PerfectTree(self._combine)

    # ============================================================
    # RFC6962 hashing rules
    # ============================================================

    def _hash_leaf(self, data: bytes) -> bytes:
        """Hash a leaf according to RFC6962.

        Args:
            data (bytes): Raw leaf data.

        Returns:
            bytes: The leaf hash, computed as ``H(0x00 || data)``.
        """
        return self.hash_fn(b"\x00" + data).digest()

    def _combine(self, left: bytes, right: bytes) -> bytes:
        """Combine two child hashes according to RFC6962.

        PerfectTree may pass ``right=None`` when constructing intermediate
        nodes. In that case the left hash is returned unchanged.

        Args:
            left (bytes): Left child hash.
            right (bytes | None): Right child hash or ``None``.

        Returns:
            bytes: The internal-node hash ``H(0x01 || left || right)``.
        """
        if right is None:
            return left
        return self.hash_fn(b"\x01" + left + right).digest()

    # ============================================================
    # Public API
    # ============================================================

    @property
    def root(self):
        """bytes | None: The current Merkle root."""
        return self.tree.root

    @property
    def size(self):
        """int: Number of leaves currently stored."""
        return self.tree.size

    def append(self, data: bytes):
        """Append a new leaf to the Merkle tree.

        Args:
            data (bytes): Raw leaf data.
        """
        leaf_hash = self._hash_leaf(data)
        self.tree.add(leaf_hash)

    # ------------------------------------------------------------
    # Inclusion proof
    # ------------------------------------------------------------
    def inclusion_proof(self, index: int):
        """Generate an inclusion proof for the leaf at ``index``.

        The proof is returned in **leaf → root** order.
        Each element is ``(sibling_hash, direction)``, where
        ``direction`` is one of:
            * ``"left"`` — sibling is on the left
            * ``"right"`` — sibling is on the right

        Args:
            index (int): Leaf index (0-based).

        Returns:
            list[tuple[bytes, str]]: Inclusion proof elements.
        """
        raw = self.tree.get_sib(index)  # returns ROOT→LEAF
        raw = list(raw)  # in case it's generator
        raw.reverse()  # convert to LEAF→ROOT

        proof = []
        for h, left_flag in raw:
            # left_flag=True  => sibling at left
            # left_flag=False => sibling at right
            direction = "left" if left_flag else "right"
            proof.append((h, direction))

        return proof

    def consistency_proof(self, old_size: int):
        """Generate a Merkle consistency proof between two tree sizes.

        This returns subtree ranges exactly as defined by
        :func:`consistency_proof_ranges`.
        The returned blocks reflect PerfectTree’s deterministic power-of-two
        decomposition and **are not merged or modified**.

        Args:
            old_size (int): Size of the earlier tree.

        Returns:
            list[tuple[int, int, bytes]]:
                A list of subtree descriptions in the form
                ``(begin, end, hash)``.

        Notes:
            This proof structure matches Certificate Transparency’s consistency
            proof model, relying on PerfectTree’s left-full layout to ensure
            reproducible prefix subtrees.
        """

        new_size = self.size
        old_ranges, added_ranges = consistency_proof_ranges(old_size, new_size)

        proof = []

        # old part
        for (s, e) in old_ranges:
            h = self.tree.get_range(s - 1, e - 1)
            proof.append((s, e, h))

        # added part
        for (s, e) in added_ranges:
            h = self.tree.get_range(s - 1, e - 1)
            proof.append((s, e, h))

        return proof
