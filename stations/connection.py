"""TCP connection handling for station branches."""

from __future__ import annotations

import logging
import socket
import time
from types import TracebackType

from .branch import Branch
from .registry import Registry

logger = logging.getLogger(__name__)

TERMINATOR = b"\n"
RECV_CHUNK = 4096


class ConnectionError_(ConnectionError):
    """Raised when a branch cannot be reached."""


class BranchConnection:
    """An open line to a single branch.

    Usable directly or as a context manager::

        with connect("midland_chambers_shy4") as branch:
            print(branch.query("*IDN?"))
    """

    def __init__(self, branch: Branch):
        self.branch = branch
        self._socket: socket.socket | None = None

    # -- lifecycle ---------------------------------------------------------

    def open(self, retries: int = 2, backoff: float = 1.0) -> "BranchConnection":
        """Open the socket, retrying transient failures with a linear backoff."""
        if self._socket is not None:
            return self

        last_error: OSError | None = None
        for attempt in range(retries + 1):
            try:
                self._socket = socket.create_connection(
                    (self.branch.host, self.branch.port), timeout=self.branch.timeout
                )
                logger.info("connected to %s at %s", self.branch.name, self.branch.endpoint)
                return self
            except OSError as exc:
                last_error = exc
                if attempt < retries:
                    delay = backoff * (attempt + 1)
                    logger.warning(
                        "connect to %s failed (%s); retrying in %.1fs",
                        self.branch.endpoint,
                        exc,
                        delay,
                    )
                    time.sleep(delay)

        raise ConnectionError_(
            f"could not connect to branch {self.branch.name!r} at {self.branch.endpoint}: {last_error}"
        ) from last_error

    def close(self) -> None:
        if self._socket is not None:
            try:
                self._socket.close()
            finally:
                self._socket = None
                logger.info("closed connection to %s", self.branch.name)

    @property
    def is_open(self) -> bool:
        return self._socket is not None

    def __enter__(self) -> "BranchConnection":
        return self.open()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    # -- io ----------------------------------------------------------------

    def _require_socket(self) -> socket.socket:
        if self._socket is None:
            raise ConnectionError_(
                f"connection to {self.branch.name!r} is not open; call open() first"
            )
        return self._socket

    def send(self, command: str) -> None:
        payload = command.encode("utf-8")
        if not payload.endswith(TERMINATOR):
            payload += TERMINATOR
        self._require_socket().sendall(payload)

    def receive(self) -> str:
        """Read until the terminator and return the decoded response."""
        sock = self._require_socket()
        buffer = bytearray()
        while TERMINATOR not in buffer:
            chunk = sock.recv(RECV_CHUNK)
            if not chunk:
                raise ConnectionError_(
                    f"branch {self.branch.name!r} closed the connection mid-response"
                )
            buffer.extend(chunk)
        return buffer.split(TERMINATOR, 1)[0].decode("utf-8").strip()

    def query(self, command: str) -> str:
        self.send(command)
        return self.receive()


def connect(
    name: str,
    *,
    registry: Registry | None = None,
    config_path: str | None = None,
    retries: int = 2,
) -> BranchConnection:
    """Resolve ``name`` in the station environment and open a connection to it."""
    registry = registry or Registry.load(config_path)
    return BranchConnection(registry.get(name)).open(retries=retries)
