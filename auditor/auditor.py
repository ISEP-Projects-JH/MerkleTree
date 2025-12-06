import grpc
import hashlib
from mk import merkle_pb2, merkle_pb2_grpc
from merkle.verifier import (
    verify_inclusion_proof,
    verify_consistency_proof,
)


def safe_int_input(prompt, min_value=None, max_value=None):
    """Safely read an integer from user input.

    This function ensures the value is a valid positive integer and,
    optionally, enforces a minimum and/or maximum allowed value.

    Args:
        prompt (str): Prompt message to display.
        min_value (int | None): Optional minimum allowed value.
        max_value (int | None): Optional maximum allowed value.

    Returns:
        int: The validated integer entered by the user.
    """
    while True:
        v = input(prompt)
        if not v.isdigit():
            print("❌ Must be a positive integer.")
            continue
        v = int(v)
        if min_value is not None and v < min_value:
            print(f"❌ Must be >= {min_value}")
            continue
        if max_value is not None and v > max_value:
            print(f"❌ Must be <= {max_value}")
            continue
        return v


class AuditorCLI:
    """Interactive CLI for verifying Merkle log correctness.

    The Auditor client connects to a remote Merkle log server and performs:

      - Retrieving audit paths (inclusion proofs)
      - Verifying membership of log entries
      - Retrieving prefix consistency proofs
      - Verifying consistency between trusted and current log states

    It is designed to model Certificate Transparency auditor logic:
    the server is not fully trusted, and verification is performed locally.
    """
    def __init__(self, addr="localhost:50051"):
        """Initialize the Auditor client and connect to the server.

        Args:
            addr (str): gRPC endpoint (default: ``localhost:50051``).

        Raises:
            SystemExit: If the server cannot be reached.
        """
        self.root = None
        self.size = None
        try:
            self.channel = grpc.insecure_channel(addr)
            grpc.channel_ready_future(self.channel).result(timeout=2)

            self.stub = merkle_pb2_grpc.LogServiceStub(self.channel)
        except Exception: # noqa
            print("❌ Cannot connect to server. Is the server running?")
            exit(1)

        # Cache initial state
        self.update_state()

    def update_state(self):
        """Retrieve the server's current size and root hash.

        This does not imply trust—only fetches state for display
        and for use as the "new" state in consistency checks.
        """
        try:
            self.size = self.stub.GetSize(merkle_pb2.Empty()).size
            self.root = self.stub.GetRoot(merkle_pb2.Empty()).root
        except grpc.RpcError as e:
            print("❌ Server error:", e.details()) # noqa
            self.size = 0
            self.root = b""

    # -------------------------------------------------------------

    def get_audit_path(self):
        """Fetch an inclusion proof for a user-selected event index.

        Returns:
            tuple[int, list[tuple[bytes, str]]] | None:
                The 1-based index and the inclusion proof,
                or ``None`` if retrieval fails.
        """
        if self.size == 0:
            print("❌ Log is empty. No audit path available.")
            return None

        index = safe_int_input("Event index (1-based): ", 1, self.size)

        try:
            reply = self.stub.GetAuditPath(
                merkle_pb2.AuditRequest(index=index)
            )
        except grpc.RpcError as e:
            print("❌ RPC error:", e.details()) # noqa
            return None

        proof = [(p.hash, p.direction) for p in reply.path]
        if not proof:
            print("⚠ Server returned empty proof (unexpected).")
        else:
            print("Audit path received:")
            for h, d in proof:
                print(f"  {d}: {h.hex()}")

        return index, proof

    # -------------------------------------------------------------

    def verify_membership(self):
        """Verify whether a user-supplied event existed at a given index.

        This performs:

          1. Prompting the user for index and event contents
          2. Requesting audit path from the server
          3. Recomputing the leaf hash
          4. Running local inclusion-proof verification

        Prints:
            Verification result as "OK" or "FAILED".
        """
        if self.size == 0:
            print("❌ Log empty: cannot verify membership.")
            return

        index = safe_int_input("Event index (1-based): ", 1, self.size)
        event = input("Event content: ").strip()
        if not event:
            print("❌ Event cannot be empty.")
            return

        try:
            reply = self.stub.GetAuditPath(
                merkle_pb2.AuditRequest(index=index)
            )
        except grpc.RpcError as e:
            print("❌ RPC error:", e.details()) # noqa
            return

        proof = [(p.hash, p.direction) for p in reply.path]

        if len(proof) == 0:
            print("ℹ Empty audit path (single-node tree).")

        leaf_hash = hashlib.sha256(b"\x00" + event.encode()).digest()
        ok = verify_inclusion_proof(leaf_hash, proof, self.root)

        print("Membership verification:", "✔ OK" if ok else "❌ FAILED")

    # -------------------------------------------------------------

    def get_consistency(self):
        """Retrieve a prefix consistency proof for a user-specified old size.

        Returns:
            tuple[int, list[tuple[int, int, bytes]]] | None:
                (old_size, list of proof blocks), or ``None`` if failed.
        """
        if self.size == 0:
            print("❌ Log is empty. No consistency proof available.")
            return None

        old = safe_int_input("Old log size: ", 0, self.size)

        if old == self.size:
            print("⚠ old_size == current_size, trivial consistency.")
            return old, []

        try:
            reply = self.stub.GetConsistencyProof(
                merkle_pb2.ConsistencyRequest(old_size=old)
            )
        except grpc.RpcError as e:
            print("❌ RPC error:", e.details()) # noqa
            return None

        blocks = [(p.begin, p.end, p.hash) for p in reply.blocks]

        if not blocks:
            print("⚠ Empty consistency proof returned.")

        print("Consistency proof blocks:")
        for b, e, h in blocks:
            print(f"  [{b},{e}] → {h.hex()}")

        return old, blocks

    # -------------------------------------------------------------

    def verify_consistency(self):
        """Verify prefix consistency between a trusted old log state
        and the server's current state.

        This performs:
            - User supplies trusted (old_size, old_root)
            - Server supplies (new_size, new_root) and proof
            - Local verification reconstructs both roots and compares

        Prints:
            Verification result ("OK" or "FAILED").
        """
        print("=== Consistency Verification ===")

        old_size = safe_int_input("Old log size: ", 0, None)

        old_root_hex = input("Trusted old root (hex): ").strip()
        if not old_root_hex:
            print("❌ Old root cannot be empty.")
            return

        try:
            expected_old_root = bytes.fromhex(old_root_hex)
        except ValueError:
            print("❌ Invalid hex string for old root.")
            return

        new_size = self.stub.GetSize(merkle_pb2.Empty()).size
        new_root = self.stub.GetRoot(merkle_pb2.Empty()).root

        try:
            reply = self.stub.GetConsistencyProof(
                merkle_pb2.ConsistencyRequest(old_size=old_size)
            )
        except grpc.RpcError as e:
            print("❌ RPC error:", e.details()) # noqa
            return

        blocks = [(b.begin, b.end, b.hash) for b in reply.blocks]

        ok = verify_consistency_proof(
            old_size=old_size,
            new_size=new_size,
            proof=blocks,
            expected_old_root=expected_old_root,
            expected_new_root=new_root,
            hash_fn=hashlib.sha256
        )

        print("Consistency verification:", "✔ OK" if ok else "❌ FAILED")

    # -------------------------------------------------------------
    # Main loop
    # -------------------------------------------------------------

    def run(self):
        """Run the interactive Auditor CLI loop."""
        while True:
            print("\n======== Auditor ========")
            print(f"Current size: {self.size}")
            print(f"Current root: {self.root.hex()}")
            print("==========================")
            print("1. Get audit path")
            print("2. Verify membership")
            print("3. Get consistency proof")
            print("4. Verify consistency")
            print("5. Exit")
            choice = input("> ").strip()

            self.update_state()

            if choice == "1":
                self.get_audit_path()
            elif choice == "2":
                self.verify_membership()
            elif choice == "3":
                self.get_consistency()
            elif choice == "4":
                self.verify_consistency()
            elif choice == "5":
                break
            else:
                print("❌ Invalid choice.")

# -------------------------------------------------------------

if __name__ == "__main__":
    AuditorCLI().run()
