from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from .normalize import normalize_url, is_excluded_href

def collect_links(page_url: str, html: str, base_host: str) -> list[tuple[str, str, str, int]]:
    """
    returns list of (link_text, href, resolved_url, is_external)
    """
    soup = BeautifulSoup(html, "lxml")
    links: list[tuple[str, str, str, int]] = []

    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        if not href or is_excluded_href(href):
            continue

        resolved = normalize_url(urljoin(page_url, href))
        host = urlparse(resolved).netloc

        is_external = 0 if host == base_host else 1
        text = a.get_text(strip=True) or ""

        links.append((text, href, resolved, is_external))

    return links
