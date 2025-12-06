import grpc
from concurrent import futures
import hashlib

from merkle.merkle_tree import MerkleTree
from mk import merkle_pb2, merkle_pb2_grpc

LOG_FILE = "log_state.txt"


class LogService(merkle_pb2_grpc.LogServiceServicer):
    """gRPC log server implementing an append-only Merkle log.

    This service exposes a Certificate-Transparency–style Merkle tree API:
    - Append new log entries
    - Query the current Merkle root
    - Query tree size
    - Generate RFC6962-compatible audit paths (inclusion proofs)
    - Generate prefix consistency proofs

    The underlying Merkle tree is backed by a PerfectTree structure,
    and log entries are persisted to a local state file.
    """
    def __init__(self):
        """Initialize the log service and load persisted log state."""
        self.tree = MerkleTree(hashlib.sha256)
        self._load_log()

    def _load_log(self):
        """Load previously stored log entries from ``LOG_FILE``.

        Each line corresponds to one appended event.
        Missing file is ignored (fresh log).
        """
        try:
            with open(LOG_FILE, "r") as f:
                for line in f:
                    event = line.rstrip("\n")
                    self.tree.append(event.encode())
        except FileNotFoundError:
            pass

    @staticmethod
    def _append_file(event: str):
        """Append a single log event to ``LOG_FILE``.

        Args:
            event (str): Raw event string to be persisted.
        """
        with open(LOG_FILE, "a") as f:
            f.write(event + "\n")

    # ---------------- API -----------------

    def GetRoot(self, request, context):
        """Return the current Merkle root.

        Args:
            request: Empty protobuf request.
            context: gRPC context.

        Returns:
            merkle_pb2.RootReply: Message containing ``root`` bytes.
        """
        return merkle_pb2.RootReply(root=self.tree.root)

    def GetSize(self, request, context):
        """Return the number of log entries currently stored.

        Args:
            request: Empty protobuf request.
            context: gRPC context.

        Returns:
            merkle_pb2.SizeReply: Message containing the integer ``size``.
        """
        return merkle_pb2.SizeReply(size=self.tree.size)

    def Append(self, request, context):
        """Append a new log entry and return updated Merkle state.

        Args:
            request (merkle_pb2.AppendRequest): Contains the ``event`` string.
            context: gRPC context.

        Returns:
            merkle_pb2.AppendReply: Contains ``new_size`` and ``new_root``.
        """
        event = request.event
        self.tree.append(event.encode())
        LogService._append_file(event)
        return merkle_pb2.AppendReply(
            new_size=self.tree.size,
            new_root=self.tree.root
        )

    def GetAuditPath(self, request, context):
        """Return the Merkle inclusion proof for a given log index.

        Args:
            request (merkle_pb2.AuditRequest):
                Contains ``index`` (1-based).
            context: gRPC context.

        Returns:
            merkle_pb2.AuditReply: Audit path with sibling hashes and directions.
        """
        index = request.index - 1  # convert to 0-based
        proof = self.tree.inclusion_proof(index)

        msg = merkle_pb2.AuditReply()
        for h, d in proof:
            msg.path.add(hash=h, direction=d)
        return msg

    def GetConsistencyProof(self, request, context):
        """Return the consistency proof between two Merkle tree sizes.

        Args:
            request (merkle_pb2.ConsistencyRequest):
                Contains ``old_size``.
            context: gRPC context.

        Returns:
            merkle_pb2.ConsistencyReply:
                Contains subtree ranges (begin, end, hash).
        """
        old = request.old_size
        proof = self.tree.consistency_proof(old)

        msg = merkle_pb2.ConsistencyReply()
        for (b, e, h) in proof:
            msg.blocks.add(begin=b, end=e, hash=h)
        return msg


def serve():
    """Start the gRPC Merkle log server.

    The server listens on port ``50051`` and serves LogService RPC methods.
    """
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    merkle_pb2_grpc.add_LogServiceServicer_to_server(LogService(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    print("Log server running at port 50051")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
