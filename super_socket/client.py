import socket, struct

from super_socket import SOCKET_PATH, InputMessage, OutputMessage, SuperSocketError


class SuperSocketClientError(SuperSocketError):
    pass


def request_socket(
    *,
    interface_name: str,
    protocol: int,
    socket_path: str | None = None,
) -> socket.socket:
    """Open raw-socket on `interface_name` by requesting it from a service.

    The `super-socket.service` must be running. This service has the required
    permission to open the raw socket. After the raw-socket was created
    successfully, the ownership of the socket is transferred to us.
    """
    socket_path = socket_path or SOCKET_PATH
    print(f"connecting to super-socket service... {socket_path}")
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(socket_path)
    except Exception as e:
        raise SuperSocketClientError("failed to connect to super-socket service") from e

    try:
        client.sendall(
            InputMessage(bind_to_interface=interface_name, protocol=protocol)
            .to_json()
            .encode()
        )
        incoming_structure = struct.calcsize("i")
        _, ancdata, _, _ = client.recvmsg(
            2,
            socket.CMSG_SPACE(incoming_structure),
        )
    except Exception as e:
        raise SuperSocketClientError("failed to request socket descriptor") from e

    for data in ancdata:
        try:
            return OutputMessage.from_cmsg(data, protocol).inner_socket
        except:
            pass

    raise SuperSocketClientError("channel closed without sending file descriptor")


if __name__ == "__main__":
    with request_socket(interface_name="lo", protocol=socket.ETH_P_ALL) as fd:
        while True:
            print(fd.recv(10))
