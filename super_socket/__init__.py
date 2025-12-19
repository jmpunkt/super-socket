import array
import socket
import struct
import subprocess
from types import TracebackType
from typing import Final, Self, cast, final
import json


SERVICE_NAME = "super-socket"
SOCKET_PATH = "/run/super-socket/listen.socket"


class SuperSocketError(Exception):
    pass


def systemd_version() -> int:
    """Return the SystemD version of the current system.

    SystemD returns a version string in the form of "systemD 258 (258.2)". This
    will return the first version number "258". The second version might include
    a patch level of the Linux distribution.
    """
    output = subprocess.run(["systemctl", "--version"], check=True, capture_output=True)
    first_line = output.stdout.splitlines()[0].decode()
    _systemd, version, _specific_version = first_line.split(" ", 2)
    return int(version)


@final
class InputMessage:
    """Message sent to the service.

    Includes all possible configuration parameters for the socket.
    """

    def __init__(
        self,
        protocol: int,
        bind_to_interface: str = "",
    ):
        self.protocol: Final = protocol
        try:
            self.bind_to_interface: Final = bind_to_interface.encode("ascii")
        except UnicodeDecodeError as e:
            raise SuperSocketError("invalid interface name") from e

    def to_json(self) -> str:
        """Serialize the object to a JSON string."""
        return json.dumps(
            {
                "protocol": self.protocol,
                "bind_to_interface": self.bind_to_interface.decode("ascii"),
            }
        )

    @classmethod
    def from_json(cls, data: str) -> Self:
        """Deserialize from a JSON string back into a Message object."""
        obj = json.loads(data)  # pyright: ignore[reportAny]
        return cls(
            protocol=obj["protocol"],  # pyright: ignore[reportAny]
            bind_to_interface=obj["bind_to_interface"],  # pyright: ignore[reportAny]
        )


@final
class OutputMessage:
    """Response sent by the service.

    Include the opened raw socket. To access the socket use the context
    manager. Once the context manager exists, the socket is closed.
    """

    def __init__(self, fd: socket.socket) -> None:
        self._fd: Final = fd

    @property
    def inner_socket(self) -> socket.socket:
        """Access the underlying socket."""
        return self._fd

    @staticmethod
    def cmsg_size() -> int:
        return socket.CMSG_SPACE(struct.calcsize("i"))

    def to_cmsg(self) -> tuple[int, int, bytes]:
        """Serialize socket into ancillary data for `socket.sendmsg`."""
        ancdata = array.array("i", [self._fd.fileno()])
        return (socket.SOL_SOCKET, socket.SCM_RIGHTS, bytes(ancdata))

    @classmethod
    def from_cmsg(cls, data: tuple[int, int, bytes], protocol: int) -> Self:
        """Deserialize socket from ancillary data for `socket.recvmsg`."""
        cmsg_level, cmsg_type, cmsg_data = data
        if cmsg_level == socket.SOL_SOCKET and cmsg_type == socket.SCM_RIGHTS:
            fd: int = cast(int, struct.unpack("i", cmsg_data)[0])
            return cls(
                socket.fromfd(
                    fd,
                    socket.AF_INET,
                    socket.SOCK_RAW,
                    protocol,
                )
            )

        raise SuperSocketError("could not find valid object inside data")

    def __enter__(self) -> socket.socket:
        return self.inner_socket

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._fd.close()
