import grpc
from mk import merkle_pb2, merkle_pb2_grpc


class WriterCLI:
    """Interactive CLI client for sending write operations to the Merkle log server.

    This client communicates with the gRPC LogService and supports:
      - Appending new log events
      - Querying current log size
      - Querying the current Merkle root

    Attributes:
        channel (grpc.Channel): gRPC communication channel.
        stub (LogServiceStub): Generated stub for invoking RPC calls.
    """
    def __init__(self, addr="localhost:50051"):
        """Initialize the writer client.

        Args:
            addr (str): Server address in ``host:port`` format.
        """
        self.channel = grpc.insecure_channel(addr)
        self.stub = merkle_pb2_grpc.LogServiceStub(self.channel)

    def append(self):
        """Append a new event to the remote Merkle log.

        Prompts the user for input and sends an Append RPC request.

        Prints:
            - Confirmation message
            - Updated log size
            - Updated Merkle root (hex)
        """
        event = input("Enter event to append: ")
        reply = self.stub.Append(merkle_pb2.EventRequest(event=event))
        print(f"✔ Event appended.")
        print(f"New size: {reply.new_size}")
        print(f"New root: {reply.new_root.hex()}")

    def show_size(self):
        """Query and print the current log size from the server."""
        size = self.stub.GetSize(merkle_pb2.Empty()).size
        print(f"Current log size: {size}")

    def show_root(self):
        """Query and print the current Merkle root from the server."""
        root = self.stub.GetRoot(merkle_pb2.Empty()).root
        print(f"Current Merkle root: {root.hex()}")

    def run(self):
        """Run the interactive CLI loop."""
        print("=== Writer Client ===")

        while True:
            print("\n1. Append event")
            print("2. Show log size")
            print("3. Show current root")
            print("4. Exit")
            choice = input("> ")

            if choice == "1":
                self.append()
            elif choice == "2":
                self.show_size()
            elif choice == "3":
                self.show_root()
            elif choice == "4":
                break
            else:
                print("Invalid choice.")


if __name__ == "__main__":
    WriterCLI().run()
