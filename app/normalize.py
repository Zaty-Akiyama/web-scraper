from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

DROP_QUERY_PREFIXES = ("utm_",)

EXCLUDE_SCHEMES = ("mailto:", "tel:", "javascript:")

def is_excluded_href(href: str) -> bool:
    s = href.strip().lower()
    return any(s.startswith(x) for x in EXCLUDE_SCHEMES)

def normalize_url(url: str) -> str:
    p = urlparse(url)

    # fragment除去
    p = p._replace(fragment="")

    # utm系など除去
    q = [(k, v) for (k, v) in parse_qsl(p.query, keep_blank_values=True)
         if not any(k.startswith(prefix) for prefix in DROP_QUERY_PREFIXES)]
    p = p._replace(query=urlencode(q, doseq=True))

    normalized = urlunparse(p)

    # 末尾スラッシュ統一（削除）
    if normalized.endswith("/") and len(normalized) > len(p.scheme + "://"):
        normalized = normalized.rstrip("/")

    return normalized
