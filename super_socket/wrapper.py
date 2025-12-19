from pathlib import Path
import socket

from super_socket import SOCKET_PATH, SuperSocketError
from super_socket.client import request_socket
from super_socket.service import is_service_running, service_start


def open_socket(
    *,
    interface_name: str,
    protocol: int,
    socket_path: str | None = None,
) -> socket.socket:
    """Open raw-socket on `interface_name` by requesting it from a privileged service.

    The `super-socket.service` must be running. This service has the required
    permission to open the raw socket. After the raw-socket was created
    successfully, the ownership of the socket is transferred to us.
    """
    if not is_service_running():
        service_start()

    timeout_counter = 0

    while not Path(SOCKET_PATH).exists():
        if timeout_counter > 10:
            raise SuperSocketError(
                "started service but socket file does not exist after timeout"
            )

    return request_socket(
        interface_name=interface_name, protocol=protocol, socket_path=socket_path
    )
