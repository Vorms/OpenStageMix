# SPDX-License-Identifier: Apache-2.0
"""Offline policy experiment. No TLS inference or production server integration."""
from dataclasses import dataclass
import re

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_ORIGIN = re.compile(rf"https://((?:{_LABEL}\.)+[a-z]{{2,63}})(?::([1-9][0-9]{{0,4}}))?")


@dataclass(frozen=True)
class OriginProof:
    """One explicit ASCII DNS origin, using the browser's serialized port."""

    origin: str

    def __post_init__(self):
        match = _ORIGIN.fullmatch(self.origin)
        if not match or len(match[1]) > 253 or any(
            label.startswith("xn--") for label in match[1].split(".")
        ):
            raise ValueError("Expected canonical HTTPS DNS origin")
        if match[2] and (int(match[2]) > 65535 or match[2] == "443"):
            raise ValueError("Invalid or redundant port")

    def allows(self, headers):
        return (
            headers.get_all("Host") == [self.origin.removeprefix("https://")]
            and headers.get_all("Origin") == [self.origin]
            and not any(key.lower() == "forwarded" or
                        key.lower().startswith("x-forwarded-") for key in headers)
        )
