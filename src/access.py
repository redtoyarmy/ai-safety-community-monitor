"""Bounded HTTPS GET transport. Site authorization is supplied by local policy."""
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from .discovery import canonical_url

USER_AGENT = 'AIResearchMonitor/0.2 (read-only research; manual runs)'


class Inaccessible(Exception):
    pass


class FailedRequest(Exception):
    pass


class BudgetExceeded(Inaccessible):
    pass


class _PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the validated IP but verify TLS against the original hostname."""
    def __init__(self, host, address, timeout):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        sock = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


class Transport:
    def __init__(self, max_requests=40, timeout=15, max_bytes=2_000_000, delay=1):
        self.remaining = max_requests
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.delay = delay
        self.last_request = 0
        self.host_requests = {}

    def get(self, url):
        canonical_url(url)
        p = urlsplit(url)
        if p.scheme != 'https' or p.port not in (None, 443):
            raise Inaccessible('Live retrieval requires HTTPS on port 443')
        if self.remaining <= 0:
            raise BudgetExceeded('Request budget exhausted')
        self.remaining -= 1
        try:
            addresses = {entry[4][0] for entry in socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)}
            if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
                raise Inaccessible('Non-public address blocked')
            # Match domain labels, not arbitrary hostname suffixes. A trailing DNS
            # root dot identifies the same host and must share its throttle state.
            hostname = p.hostname.lower().rstrip('.')
            is_arxiv = hostname == 'arxiv.org' or hostname.endswith('.arxiv.org')
            host_delay = 3 if is_arxiv else self.delay
            time.sleep(max(0, self.delay - (time.monotonic() - self.last_request),
                           host_delay - (time.monotonic() - self.host_requests.get(hostname, 0))))
            self.last_request = time.monotonic()
            self.host_requests[hostname] = self.last_request
            connection = _PinnedHTTPS(p.hostname, sorted(addresses, key=lambda a: (ipaddress.ip_address(a).version, a))[0], self.timeout)
            try:
                target = p.path or '/'
                if p.query:
                    target += '?' + p.query
                connection.request('GET', target, headers={'User-Agent': USER_AGENT, 'Accept-Encoding': 'identity'})
                response = connection.getresponse()
                if 300 <= response.status < 400 or response.status in (401, 403, 404, 410, 451):
                    raise Inaccessible(f'HTTP {response.status}; no redirects or access bypass')
                if response.status != 200:
                    raise FailedRequest(f'HTTP {response.status}; no automatic retry')
                body = response.read(self.max_bytes + 1)
                if len(body) > self.max_bytes:
                    raise FailedRequest('Response exceeds byte limit')
                return body
            finally:
                connection.close()
        except (OSError, http.client.HTTPException) as exc:
            raise FailedRequest(f'{type(exc).__name__}: {exc}') from exc


def approved(entry):
    return (entry.get('approved') is True and isinstance(entry.get('rules_url'), str)
            and entry['rules_url'].startswith('https://')
            and isinstance(entry.get('authorization'), str) and bool(entry['authorization'].strip()))


def fetch_page(url, policy, transport):
    # Policy is operator-owned configuration, never extracted from retrieved content.
    if not approved(policy):
        raise Inaccessible('Page access has not been authorized in local policy')
    p = urlsplit(url)
    robots = RobotFileParser()
    robots.parse(transport.get(f'https://{p.netloc}/robots.txt').decode('utf-8').splitlines())
    if not robots.can_fetch(USER_AGENT, url):
        raise Inaccessible('robots.txt disallows page retrieval')
    delay = robots.crawl_delay(USER_AGENT)
    if delay and hasattr(transport, 'delay'):
        transport.delay = max(transport.delay, delay)
    return transport.get(url)
