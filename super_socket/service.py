import asyncio
from pathlib import Path
import socket
import subprocess
import sys
import getpass

from super_socket import (
    SOCKET_PATH,
    SERVICE_NAME,
    InputMessage,
    OutputMessage,
    systemd_version,
)

_SERVICE_TIMEOUT_SECONDS = 60.0 * 10.0  # 10 minutes


def service_start(*, python_executable: Path | None = None):
    result = subprocess.run(["systemctl", "status", SERVICE_NAME])

    used_python_executable = python_executable or Path(sys.executable)

    version = systemd_version()

    assert version >= 206, "systemd-run requires systemd version"
    assert version >= 206, "--unit requires systemd version"
    assert version >= 211, "--property requires systemd version"
    assert version >= 236, "--collect requires systemd version"

    if result.returncode != 0:
        result = subprocess.run(
            [
                "systemd-run",
                "--collect",
                "--unit=super-socket",
                "--property=RuntimeDirectory=super-socket",
                "--property=AmbientCapabilities=CAP_NET_RAW",
                f"--property=User={getpass.getuser()}",
                str(used_python_executable),
                __file__,
            ],
        )
        if result.returncode != 0:
            print(result.stdout)
            print(result.stderr)
            result.check_returncode()


def is_service_running() -> bool:
    result = subprocess.run(
        ["systemctl", "is-active", "--quiet", SERVICE_NAME],
    )
    return result.returncode == 0


async def service_main():
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(SOCKET_PATH)
    server.listen(8)
    server.setblocking(False)

    loop = asyncio.get_event_loop()

    with server as server:
        print(f"Service listening on {SOCKET_PATH}")

        while True:
            async with asyncio.timeout(_SERVICE_TIMEOUT_SECONDS):
                connection, _ = await loop.sock_accept(server)
                print("Client connected")

                with connection:
                    params = (await loop.sock_recv(connection, 1024)).decode()
                    print(f"Received parameters: {params}")
                    message = InputMessage.from_json(params)

                    output = OutputMessage(
                        socket.socket(
                            socket.AF_PACKET,
                            socket.SOCK_RAW,
                            socket.htons(message.protocol),
                        )
                    )
                    with output:
                        # no async API for this
                        _ = connection.sendmsg([b"FD"], [output.to_cmsg()])
                        print("Sent raw socket fd to client")


if __name__ == "__main__":
    asyncio.run(service_main())
