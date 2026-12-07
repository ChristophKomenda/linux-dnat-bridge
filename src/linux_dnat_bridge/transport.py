"""Bounded HTTP transport with optional verified TLS deployment."""

import ipaddress
import ssl
import threading

from http.server import HTTPServer
from socketserver import ThreadingMixIn


def validate_transport(
    bind,
    certificate=None,
    private_key=None,
    allow_remote=False,
):
    """Reject implicit remote access and remote plaintext HTTP."""

    try:
        address = ipaddress.IPv4Address(bind)
    except ValueError as exc:
        raise ValueError(
            "An explicit IPv4 bind address is required"
        ) from exc

    if address.is_multicast or address.is_reserved:
        raise ValueError("Unsupported bind address")

    if bool(certificate) != bool(private_key):
        raise ValueError(
            "Certificate and private key are both required"
        )

    if not address.is_loopback:
        if not allow_remote:
            raise ValueError(
                "Remote access requires explicit opt-in"
            )

        if not certificate or not private_key:
            raise ValueError(
                "Remote access requires TLS"
            )

        if address.is_unspecified:
            raise ValueError(
                "Wildcard binding is not supported"
            )

    return str(address)


def create_tls_context(certificate, private_key):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)

    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.options |= ssl.OP_NO_COMPRESSION

    context.load_cert_chain(
        certfile=certificate,
        keyfile=private_key,
    )

    return context


class SecureDiagnosticsServer(
    ThreadingMixIn,
    HTTPServer,
):
    """Bounded concurrent connections and optional TLS."""

    daemon_threads = True
    block_on_close = False
    allow_reuse_address = True
    request_queue_size = 16

    def __init__(
        self,
        address,
        handler,
        tls_context=None,
        max_connections=8,
        connection_timeout=5,
    ):
        if not 1 <= max_connections <= 64:
            raise ValueError("Invalid connection limit")

        if not 1 <= connection_timeout <= 30:
            raise ValueError("Invalid connection timeout")

        if (
            not ipaddress.IPv4Address(address[0]).is_loopback
            and tls_context is None
        ):
            raise ValueError("Remote transport requires TLS")

        self.tls_context = tls_context
        self.connection_timeout = connection_timeout

        self.slots = threading.BoundedSemaphore(
            max_connections
        )

        super().__init__(address, handler)

    def get_request(self):
        connection, address = super().get_request()

        connection.settimeout(
            self.connection_timeout
        )

        return connection, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return

        try:
            super().process_request(
                request,
                client_address,
            )
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(
        self,
        request,
        client_address,
    ):
        connection = request

        try:
            if self.tls_context is not None:
                connection = self.tls_context.wrap_socket(
                    request,
                    server_side=True,
                    do_handshake_on_connect=False,
                )

                connection.settimeout(
                    self.connection_timeout
                )

                connection.do_handshake()

            self.finish_request(
                connection,
                client_address,
            )

        except (OSError, ssl.SSLError):
            pass

        except Exception:
            self.handle_error(
                connection,
                client_address,
            )

        finally:
            try:
                self.shutdown_request(connection)
            finally:
                self.slots.release()
