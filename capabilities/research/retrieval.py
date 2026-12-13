"""Retrieval layer — S7 + S9 + S-NIM-04 SSRF Hardening.

Handles bounded retrieval, HTTP error states, timeouts, content size limits,
deterministic URL normalization, PDF document text extraction, and strict
Server-Side Request Forgery (SSRF) protection.

S9 additions:
  - PDF document retrieval and text extraction via pypdf
  - Bounded binary streaming for documents (max download byte limits)
  - Resilient handling of malformed or password-protected PDFs

S-NIM-04 additions:
  - SafeUrlValidator: scheme allowlist (http/https), port allowlist,
    pre-request DNS resolution, private/loopback/link-local/cloud-metadata IP
    blocking, IPv6-mapped IPv4 checks, and per-hop redirect validation.
"""

from __future__ import annotations

import io
import ipaddress
import socket
import urllib.parse
from collections.abc import Callable

import httpx

from core.contracts.research import (
    ResearchSource,
    RetrievedContent,
    SourceRetriever,
)
from core.log import get_logger

logger = get_logger(__name__)

# Hard cap on raw binary downloads (10 MB) to prevent DOS / memory exhaustion
MAX_PDF_DOWNLOAD_BYTES = 10 * 1024 * 1024
DEFAULT_MAX_REDIRECTS = 5
ALLOWED_SCHEMES = frozenset({"http", "https"})
ALLOWED_PORTS = frozenset({80, 443, 8080, 8443})

BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
        "169.254.169.254",
        "0.0.0.0",
        "[::1]",
        "::1",
    }
)

_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")


class SSRFBlockedError(PermissionError):
    """Raised when a URL or redirect destination violates SSRF safety policy."""


def _is_ip_prohibited(ip_str: str) -> tuple[bool, str]:
    """Return (is_prohibited, reason) for an IPv4 or IPv6 address string."""
    # Strip IPv6 zone index if present (e.g. fe80::1%eth0)
    clean_ip = ip_str.split("%")[0].strip("[]")
    try:
        addr = ipaddress.ip_address(clean_ip)
    except ValueError:
        return True, f"Invalid IP address format: '{ip_str}'"

    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if addr.is_loopback:
        return True, f"Loopback address prohibited: {addr}"
    if addr.is_link_local:
        return True, f"Link-local / cloud metadata address prohibited: {addr}"
    if addr.is_private:
        return True, f"Private network address prohibited: {addr}"
    if addr.is_multicast:
        return True, f"Multicast address prohibited: {addr}"
    if addr.is_reserved:
        return True, f"Reserved address prohibited: {addr}"
    if addr.is_unspecified:
        return True, f"Unspecified address prohibited: {addr}"
    if isinstance(addr, ipaddress.IPv4Address) and addr in _CGNAT_NETWORK:
        return True, f"Shared/CGNAT address prohibited: {addr}"

    return False, ""


class SafeUrlValidator:
    """Validates URLs and resolved DNS targets against SSRF attacks."""

    def __init__(
        self,
        allowed_schemes: frozenset[str] = ALLOWED_SCHEMES,
        allowed_ports: frozenset[int] = ALLOWED_PORTS,
        resolver: Callable[[str, int], list[str]] | None = None,
    ) -> None:
        self.allowed_schemes = allowed_schemes
        self.allowed_ports = allowed_ports
        self._resolver = resolver or self._default_resolve

    @staticmethod
    def _default_resolve(hostname: str, port: int) -> list[str]:
        """Resolve hostname to all A/AAAA IP strings via OS socket resolver."""
        try:
            infos = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
        except socket.gaierror as exc:
            raise SSRFBlockedError(f"DNS resolution failed for host '{hostname}': {exc}") from exc
        ips: list[str] = []
        for info in infos:
            sockaddr = info[4]
            if sockaddr and isinstance(sockaddr[0], str):
                ips.append(sockaddr[0])
        if not ips:
            raise SSRFBlockedError(f"DNS resolution returned no addresses for '{hostname}'")
        return ips

    def validate(self, url: str) -> str:
        """Validate URL scheme, host, port, and all resolved IP addresses.

        Returns the stripped URL if safe, or raises SSRFBlockedError.
        """
        if not url or not url.strip():
            raise SSRFBlockedError("Empty URL is not allowed")

        raw = url.strip()
        try:
            parsed = urllib.parse.urlparse(raw)
        except Exception as exc:
            raise SSRFBlockedError(f"Malformed URL '{raw}': {exc}") from exc

        scheme = (parsed.scheme or "").lower()
        if scheme not in self.allowed_schemes:
            raise SSRFBlockedError(
                f"Prohibited URL scheme '{scheme}'. Only http and https are allowed."
            )

        if parsed.username or parsed.password:
            raise SSRFBlockedError("URLs containing embedded credentials are prohibited.")

        hostname = (parsed.hostname or "").lower().strip()
        if not hostname:
            raise SSRFBlockedError("URL is missing a valid hostname.")

        if (
            hostname in BLOCKED_HOSTNAMES
            or hostname.endswith(".internal")
            or hostname.endswith(".local")
        ):
            raise SSRFBlockedError(f"Prohibited hostname: '{hostname}'")

        try:
            port = parsed.port
        except ValueError as exc:
            raise SSRFBlockedError(f"Invalid port in URL: {exc}") from exc

        effective_port = port if port is not None else (443 if scheme == "https" else 80)
        if effective_port not in self.allowed_ports:
            raise SSRFBlockedError(
                f"Prohibited port {effective_port}. Allowed ports: {sorted(self.allowed_ports)}"
            )

        # Check if hostname is already an IP literal
        try:
            ipaddress.ip_address(hostname.strip("[]"))
            is_literal = True
        except ValueError:
            is_literal = False

        if is_literal:
            blocked, reason = _is_ip_prohibited(hostname)
            if blocked:
                raise SSRFBlockedError(reason)
            return raw

        # Resolve DNS and check every returned IP address (prevents multi-record bypass)
        resolved_ips = self._resolver(hostname, effective_port)
        for ip_str in resolved_ips:
            blocked, reason = _is_ip_prohibited(ip_str)
            if blocked:
                raise SSRFBlockedError(f"Host '{hostname}' resolved to prohibited IP ({reason})")

        return raw


def validate_safe_url(
    url: str,
    resolver: Callable[[str, int], list[str]] | None = None,
) -> str:
    """Convenience helper to validate a URL against SSRF rules."""
    validator = SafeUrlValidator(resolver=resolver)
    return validator.validate(url)


def normalize_url(url: str) -> str:
    """Normalize a URL for deduplication.

    1. Lowercase scheme and host.
    2. Strip common default ports (80, 443).
    3. Strip trailing slashes.
    4. Strip common analytics query parameters (utm_*).
    5. Strip fragments.
    """
    try:
        parsed = urllib.parse.urlparse(url.strip())
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()

        # Remove default ports
        if scheme == "http" and netloc.endswith(":80"):
            netloc = netloc[:-3]
        elif scheme == "https" and netloc.endswith(":443"):
            netloc = netloc[:-4]

        path = parsed.path
        if path.endswith("/"):
            path = path[:-1]

        # Strip query params except important ones
        query_params = urllib.parse.parse_qsl(parsed.query)
        filtered_params = [
            (k, v)
            for k, v in query_params
            if not k.lower().startswith("utm_") and k.lower() != "ref"
        ]
        query = ""
        if filtered_params:
            query = "?" + urllib.parse.urlencode(filtered_params)

        return f"{scheme}://{netloc}{path}{query}"
    except Exception:
        return url.strip().lower().rstrip("/")


def extract_text_from_pdf_bytes(pdf_bytes: bytes, max_chars: int) -> tuple[str, bool]:
    """Extract plain text from raw PDF bytes using pypdf.

    Returns:
        (extracted_text, truncated)
    """
    try:
        import pypdf
    except ImportError:
        logger.error("pypdf package not installed. Run: pip install pypdf")
        raise RuntimeError("pypdf is required for PDF extraction")

    try:
        reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        logger.warning("Failed to parse PDF binary: %s", exc)
        raise ValueError(f"Malformed or unreadable PDF document: {exc}") from exc

    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:
            logger.warning("PDF is password-protected/encrypted: %s", exc)
            raise ValueError("PDF is encrypted and password-protected") from exc

    extracted_pages: list[str] = []
    char_count = 0
    truncated = False

    for page_idx, page in enumerate(reader.pages):
        try:
            page_text = page.extract_text() or ""
        except Exception as page_exc:
            logger.debug("Failed extracting page %d: %s", page_idx, page_exc)
            continue

        if not page_text.strip():
            continue

        extracted_pages.append(page_text)
        char_count += len(page_text)

        if char_count >= max_chars:
            truncated = True
            logger.debug(
                "PDF text truncated at %d characters across %d pages",
                max_chars,
                page_idx + 1,
            )
            break

    full_text = "\n\n".join(extracted_pages)[:max_chars]
    if not full_text.strip():
        raise ValueError("PDF document contains no extractable text (may be scanned image)")

    return full_text, truncated


class HttpxRetriever(SourceRetriever):
    """Production HTTP retriever using httpx supporting HTML, Text, and PDF documents.

    Enforces SSRF validation on initial URL and every redirect hop, hard bounds
    on content size, request timeouts, and redirect counts.
    """

    def __init__(
        self,
        name: str = "httpx-retriever",
        validator: SafeUrlValidator | None = None,
        max_redirects: int = DEFAULT_MAX_REDIRECTS,
        max_pdf_bytes: int = MAX_PDF_DOWNLOAD_BYTES,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name = name
        self.validator = validator or SafeUrlValidator()
        self.max_redirects = max(0, max_redirects)
        self.max_pdf_bytes = max_pdf_bytes
        self._transport = transport

    def retrieve(self, source: ResearchSource, max_chars: int, timeout: float) -> RetrievedContent:
        logger.info("Retrieving content for %s (timeout=%.1fs)", source.url, timeout)

        # 1. Validate initial URL before opening any network connection
        current_url = self.validator.validate(source.url)

        limits = httpx.Limits(max_keepalive_connections=2, max_connections=5)
        headers = {"User-Agent": "NAV-Research-Bot/1.0 (+https://github.com/anti-grav/nav)"}

        with httpx.Client(
            limits=limits,
            headers=headers,
            follow_redirects=False,
            transport=self._transport,
        ) as client:
            redirects_followed = 0
            while True:
                try:
                    # Re-validate on every hop to mitigate DNS rebinding and unsafe redirects
                    self.validator.validate(current_url)

                    with client.stream("GET", current_url, timeout=timeout) as response:
                        if getattr(response, "is_redirect", False) is True or (isinstance(getattr(response, "status_code", None), int) and 300 <= response.status_code < 400):
                            location = response.headers.get("location")
                            if not location:
                                raise ValueError("Redirect response missing Location header")
                            redirects_followed += 1
                            if redirects_followed > self.max_redirects:
                                raise SSRFBlockedError(
                                    f"Exceeded maximum redirects ({self.max_redirects})"
                                )
                            next_url = urllib.parse.urljoin(current_url, location.strip())
                            # Validate redirect target immediately
                            self.validator.validate(next_url)
                            current_url = next_url
                            continue

                        response.raise_for_status()
                        content_type = response.headers.get("content-type", "").lower()
                        url_lower = current_url.lower()
                        is_pdf = "application/pdf" in content_type or url_lower.endswith(".pdf")

                        if is_pdf:
                            byte_chunks: list[bytes] = []
                            byte_count = 0
                            for chunk in response.iter_bytes(chunk_size=8192):
                                byte_chunks.append(chunk)
                                byte_count += len(chunk)
                                if byte_count >= self.max_pdf_bytes:
                                    logger.warning(
                                        "PDF download exceeded cap of %d bytes for %s",
                                        self.max_pdf_bytes,
                                        current_url,
                                    )
                                    break
                            raw_pdf = b"".join(byte_chunks)
                            pdf_text, truncated = extract_text_from_pdf_bytes(raw_pdf, max_chars)
                            return RetrievedContent(
                                source_id=source.source_id,
                                text=pdf_text,
                                content_type="application/pdf",
                                truncated=truncated,
                            )

                        if not any(t in content_type for t in ("text/", "json", "xml")):
                            raise ValueError(f"Unsupported content type: {content_type}")

                        text_chunks: list[str] = []
                        char_count = 0
                        truncated = False
                        for chunk_str in response.iter_text(chunk_size=4096):
                            text_chunks.append(chunk_str)
                            char_count += len(chunk_str)
                            if char_count >= max_chars:
                                truncated = True
                                logger.warning(
                                    "Content truncated at limit of %d characters",
                                    max_chars,
                                )
                                break

                        full_text = "".join(text_chunks)[:max_chars]
                        return RetrievedContent(
                            source_id=source.source_id,
                            text=full_text,
                            content_type=content_type,
                            truncated=truncated,
                        )
                except httpx.TimeoutException as exc:
                    logger.error("Timeout retrieving %s: %s", current_url, exc)
                    raise TimeoutError(f"HTTP request timed out after {timeout} seconds") from exc
                except Exception as exc:
                    logger.error("Failed to retrieve %s: %s", current_url, exc)
                    raise exc


class MockRetriever(SourceRetriever):
    """Offline-friendly retriever. Matches URLs against canned responses
    or generates representative technical text dynamically."""

    def __init__(
        self,
        name: str = "mock-retriever",
        enforce_ssrf: bool = True,
    ) -> None:
        self.name = name
        self._preset_responses: dict[str, str] = {}
        self._enforce_ssrf = enforce_ssrf
        # For MockRetriever we validate URL structure/IP literals without live DNS lookup
        self._validator = SafeUrlValidator(resolver=lambda host, port: ["93.184.216.34"])

    def add_response(self, url: str, content: str) -> None:
        normalized = normalize_url(url)
        self._preset_responses[normalized] = content

    def retrieve(self, source: ResearchSource, max_chars: int, timeout: float) -> RetrievedContent:
        if self._enforce_ssrf:
            self._validator.validate(source.url)

        normalized = normalize_url(source.url)
        if normalized in self._preset_responses:
            text = self._preset_responses[normalized][:max_chars]
            return RetrievedContent(
                source_id=source.source_id,
                text=text,
                content_type="text/plain",
                truncated=len(text) >= max_chars,
            )

        # Dynamic technical article content generator
        if "solid-state-intro" in normalized:
            content = (
                "Solid-state battery interfaces are plagued by high contact resistance. "
                "Because solid materials do not wet electrode surfaces like liquid "
                "electrolytes do, microscopic gaps form at the interface. This limits ion "
                "transport and causes local current concentration. Recent studies confirm "
                "that high manufacturing pressure can lower this resistance, but it "
                "introduces significant mechanical stress, leading to cathode fracture."
            )
        elif "sulfide-vs-oxide" in normalized:
            content = (
                "Sulfide solid electrolytes offer exceptional ionic conductivity "
                "(exceeding 10-2 S/cm), approaching liquid organic electrolytes. "
                "However, they are highly reactive with ambient moisture, releasing toxic "
                "hydrogen sulfide (H2S) gas. In contrast, oxide electrolytes (LLZO) "
                "are chemically stable in air, but exhibit lower bulk conductivity and "
                "are brittle, making mechanical roll-to-roll processing difficult."
            )
        elif "manufacturing-scale" in normalized:
            content = (
                "Scaling solid-state battery assembly requires re-purposing existing "
                "roll-to-roll lithium-ion equipment. However, sulfide electrolytes "
                "must be processed in ultra-dry environments with a dew point below -50°C. "
                "Furthermore, continuous high-pressure calendering is required to ensure "
                "contact, which frequently tears thin solid electrolyte separator films."
            )
        elif "dendrite-prevention" in normalized:
            content = (
                "US Patent 1102934 details a composite polymer-ceramic interlayer that "
                "suppresses lithium dendrites. Despite early theories that solid "
                "electrolytes would block dendrites, experiments prove lithium dendrites "
                "propagate through solid electrolyte grain boundaries. This invention "
                "utilizes a self-healing polymer matrix with dispersed LLZO nanoparticles."
            )
        else:
            content = (
                f"Mock technical corpus content for {source.url}. "
                "Investigating relevant parameters and unresolved structural challenges."
            )

        text = content[:max_chars]
        return RetrievedContent(
            source_id=source.source_id,
            text=text,
            content_type="text/plain",
            truncated=len(text) >= max_chars,
        )
