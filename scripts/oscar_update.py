#!/usr/bin/env python3
"""Run the OSCAR update-modules service.

Configuration is read from environment variables so that secrets
(OSCAR_SERVICE_TOKEN) are not baked into the script or its arguments.
"""

from __future__ import annotations

import os
import sys

from oscar_python import client_anon

DEFAULT_SERVICE_NAME = "update-modules-service"
DEFAULT_CLUSTER_ID = "oscar-ai4eosc"
DEFAULT_METADATA_PATH = "metadata.json"


def get_required_env(name: str) -> str:
    """Return the value of *name*, exiting with a clear error if unset."""
    value = os.environ.get(name)
    if value is None:
        sys.exit(f"ERROR: required environment variable {name} is not set")
    return value


def main() -> None:
    """Construct the OSCAR client and run the configured service."""
    endpoint = get_required_env("OSCAR_ENDPOINT")
    service_token = get_required_env("OSCAR_SERVICE_TOKEN")

    service_name = os.environ.get("OSCAR_SERVICE_NAME", DEFAULT_SERVICE_NAME)
    metadata_path = os.environ.get("METADATA_PATH", DEFAULT_METADATA_PATH)
    cluster_id = os.environ.get("OSCAR_CLUSTER_ID", DEFAULT_CLUSTER_ID)

    client = client_anon.AnonymousClient(
        {
            "cluster_id": cluster_id,
            "endpoint": endpoint,
            "ssl": "true",
        }
    )
    client.run_service(service_name, token=service_token, input=metadata_path)


if __name__ == "__main__":
    main()
