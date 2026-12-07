import json
import os
import socket
from pathlib import Path

from snapshot import publish
from linux_dnat_bridge.api import main

credentials = json.loads(
    Path("/fixture/credentials.json").read_text()
)

os.environ["DNAT_BRIDGE_API_TOKEN"] = (
    credentials["token"]
)

publish()

address = socket.gethostbyname(
    socket.gethostname()
)

main([
    "--snapshot", "/fixture/snapshot.json",
    "--host-id", credentials["host_id"],
    "--bind", address,
    "--port", "9110",
    "--allow-remote",
    "--tls-cert", "/fixture/cert.pem",
    "--tls-key", "/fixture/key.pem",
])
