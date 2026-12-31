# SPDX-License-Identifier: Apache-2.0
"""Loopback header simulation only. Never receives music or diagnostic data."""
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import unittest

from tools.diagnostic_origin_proof import OriginProof


class ProofTests(unittest.TestCase):
    def test_configuration(self):
        for value in ("", "null", "http://a.test", "https://*.test",
                      "https://a.test/", "https://a.test:443", "https://A.test",
                      "https://user@a.test", "https://a.test:0", "https://a.test:65536",
                      "https://a.test?x", "https://a.test\n", "https://127.0.0.1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                OriginProof(value)

    def test_loopback(self):
        for host in ("practice.test", "practice.test:8443"):
            origin = "https://" + host
            policy = OriginProof(origin)

            class Handler(BaseHTTPRequestHandler):
                def do_POST(self):
                    self.send_response_only(204 if policy.allows(self.headers) else 403)
                    self.end_headers()

            with HTTPServer(("127.0.0.1", 0), Handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                h, o = ("Host", host), ("Origin", origin)
                try:
                    for headers in ([h, o], [h], [o], [h, o, h], [h, o, o],
                                    [("Host", "other.test"), o], [("Host", ""), o],
                                    [("Host", "other.test"), ("Origin", "https://other.test")],
                                    [h, o, ("Forwarded", "proto=https")],
                                    [h, o, ("X-Forwarded-Host", host)],
                                    [h, ("Origin", "http://" + host), ("X-Forwarded-Proto", "https")],
                                    *([h, ("Origin", v)] for v in ("", "null", origin + "/",
                                      origin + ".evil", "https://practice.test:9443", "*"))):
                        with self.subTest(headers=headers):
                            client = HTTPConnection(*server.server_address, timeout=3)
                            try:
                                client.putrequest("POST", "/", skip_host=True)
                                for key, value in headers:
                                    client.putheader(key, value)
                                client.endheaders()
                                self.assertEqual(client.getresponse().status,
                                                 204 if headers == [h, o] else 403)
                            finally:
                                client.close()
                finally:
                    server.shutdown()
                    thread.join()
