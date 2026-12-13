"""SSRF and Security tests for Research retrieval boundary — S-NIM-04."""

from __future__ import annotations

import httpx
import pytest

from capabilities.research.retrieval import (
    HttpxRetriever,
    SafeUrlValidator,
    SSRFBlockedError,
)
from core.contracts.research import ResearchSource


class TestSafeUrlValidator:
    """Test deterministic SSRF protection across schemes, IPs, hostnames, and ports."""

    def test_blocks_non_http_schemes(self) -> None:
        validator = SafeUrlValidator()
        with pytest.raises(SSRFBlockedError, match="Prohibited URL scheme"):
            validator.validate("file:///etc/passwd")

        with pytest.raises(SSRFBlockedError, match="Prohibited URL scheme"):
            validator.validate("gopher://127.0.0.1:70")

        with pytest.raises(SSRFBlockedError, match="Prohibited URL scheme"):
            validator.validate("ftp://example.com/test")

    def test_blocks_embedded_credentials(self) -> None:
        validator = SafeUrlValidator()
        with pytest.raises(SSRFBlockedError, match="embedded credentials"):
            validator.validate("http://admin:secret@example.com")

    def test_blocks_prohibited_ports(self) -> None:
        validator = SafeUrlValidator()
        with pytest.raises(SSRFBlockedError, match="Prohibited port"):
            validator.validate("http://example.com:22")

        with pytest.raises(SSRFBlockedError, match="Prohibited port"):
            validator.validate("http://example.com:3306")

    def test_blocks_loopback_and_internal_hostnames(self) -> None:
        validator = SafeUrlValidator()
        for host in [
            "localhost",
            "metadata.google.internal",
            "service.local",
            "127.0.0.1",
            "::1",
        ]:
            with pytest.raises(SSRFBlockedError):
                validator.validate(f"http://{host}/resource")

    def test_blocks_private_and_link_local_ips(self) -> None:
        # Mock DNS resolver returning private / link-local addresses
        def fake_resolver(host: str, port: int) -> list[str]:
            if "private-corp" in host:
                return ["10.0.0.5"]
            if "home-router" in host:
                return ["192.168.1.1"]
            if "cloud-meta" in host:
                return ["169.254.169.254"]
            if "loopback-alias" in host:
                return ["127.0.0.2"]
            return ["93.184.216.34"]

        validator = SafeUrlValidator(resolver=fake_resolver)

        with pytest.raises(SSRFBlockedError, match="Private network address prohibited"):
            validator.validate("http://private-corp.net")

        with pytest.raises(SSRFBlockedError, match="Private network address prohibited"):
            validator.validate("http://home-router.org")

        with pytest.raises(SSRFBlockedError, match="Link-local / cloud metadata address"):
            validator.validate("http://cloud-meta.io")

        with pytest.raises(SSRFBlockedError, match="Loopback address prohibited"):
            validator.validate("http://loopback-alias.com")

    def test_allows_valid_public_domain(self) -> None:
        def fake_resolver(host: str, port: int) -> list[str]:
            return ["93.184.216.34"]

        validator = SafeUrlValidator(resolver=fake_resolver)
        safe = validator.validate("https://example.com/research/paper")
        assert safe == "https://example.com/research/paper"


class TestHttpxRetrieverSSRFEnforcement:
    """Test HttpxRetriever enforcement of SSRF rules and redirect protection."""

    def test_retriever_blocks_private_ip_before_connect(self) -> None:
        retriever = HttpxRetriever(
            validator=SafeUrlValidator(resolver=lambda h, p: ["10.10.10.10"])
        )
        source = ResearchSource(
            source_id="src_test",
            url="http://internal-host.corp/api",
            canonical_url="http://internal-host.corp/api",
            title="Internal API",
        )
        with pytest.raises(SSRFBlockedError):
            retriever.retrieve(source, max_chars=1000, timeout=2.0)

    def test_retriever_blocks_unsafe_redirect(self) -> None:
        def fake_transport_handler(request: httpx.Request) -> httpx.Response:
            if "public-site.com" in str(request.url):
                return httpx.Response(
                    status_code=302,
                    headers={"Location": "http://127.0.0.1:8000/secret"},
                )
            return httpx.Response(status_code=200, text="Internal Secret")

        transport = httpx.MockTransport(fake_transport_handler)
        validator = SafeUrlValidator(
            resolver=lambda h, p: ["93.184.216.34"] if "public" in h else ["127.0.0.1"]
        )
        retriever = HttpxRetriever(validator=validator, transport=transport)

        source = ResearchSource(
            source_id="src_redir",
            url="http://public-site.com/start",
            canonical_url="http://public-site.com/start",
            title="Public Site",
        )
        with pytest.raises(SSRFBlockedError):
            retriever.retrieve(source, max_chars=1000, timeout=2.0)
