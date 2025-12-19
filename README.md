# super-socket

Proof of concept for binding privileged sockets with SystemD services for
Python. Invoke your Python program like normal and privileged sockets are
authenticated by Polkit. Removign the need for running your program with `sudo`
or similar techniques. Consecutive invocations of the program are cached by the
service.

This package is only feasible for development. Do not use this in deployed
software.

## Use Case

When developing with, e.g., raw sockets in Python, then elevated permission are
required to access such sockets.

The main goal of _this_ package is developer experience. A developer should be
able to use this in any environment and editor, without having to set up
anything. The usage should be transparent and no additional setup steps.

Security is not the main focus of this, since it used in a development
environment anyway. All the previously mentioned mechanism also have certain
security implications.

## Internals

This package works by spawning a Systemd service which runs with privileged
permissions. The service opens the socket and passes the socket to the caller
(via IPC). The caller can now use the socket without requiring additional
permissions.

Starting the service requires permissions. The service is persistent across
runs. Restarting the program does not require restarting the service. As a
result, the user inputs the admin password (into Polkit) once. The previous
system state can be restored by either stopping the service manually or
rebooting the system.

## Comparison

There are multiple ways to archive this. The easiest and most obvious way is to
use a `sudo` like program to elevate the permissions of the process. However,
the user now has to configure their IDE or editor to run the program with
`sudo`. This requires the user configure the settings and this might not be
straight forward, depending on the setup.

If we do not want to require an extra configuration step inside the editor or
IDE, then we can modify the executable. On Linux, the user can set capabilities
on the executable. The user can run the executable like normal and bind, e.g.,
raw sockets. The downside is that we have to modify the executable. This might
not always be possible, e.g., on immutable systems. Additionally, this implies
that all invocations run with these permissions. It is not recommended to apply
capabilities to global programs for security reasons.

To solve the security issue, the user can create a virtual Python environment
which copies the binaries. Now only the executable inside the virtual
environment has the capabilities. This also works on immutable
distributions. Normally, the user works with a virtual environment anyway. The
only different is how this environment is created. The downside with this
approach is the compatibility with editors and IDEs. Some of them might not use
the virtual environment correctly, depending on the used package manager
(e.g. Poetry).

This is where this package comes in. It works with all SystemD setups, where the
Polkit is set up properly. There is no setup phase and from the perspective of
the editor or IDE, it works like any other Python executable.

## Security

This is general not safe to use for general purpose. Only use it for development
work. The spawned service can be used by any process running with the same user,
thus allowing any user process to open a privileged socket.

The service will automatically shutdown after 10 minutes without traffic.

## Example Usage

In this example the loopback interface is continuously read.

`pyproject.toml`
```toml
[project]
dependencies = [
  "super-socket @ git+https://github.com/jmpunkt/super-socket",
]
```

`main.py`
```py
if __name__ == "__main__":
    with open_socket(interface_name="lo", protocol=socket.ETH_P_ALL) as fd:
        while True:
            print(fd.recv(10))
```
