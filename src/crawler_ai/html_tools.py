from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urldefrag
import re

TOKEN_RE = re.compile(r"[A-Za-z0-9]{2,}")


class LinkParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self.links = set()
        self.title = []
        self.body = []
        self._in_title = False
        self._in_script_like = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            href = attrs.get("href")
            if href:
                normalized = normalize_url(self.base_url, href)
                if normalized:
                    self.links.add(normalized)
        elif tag == "title":
            self._in_title = True
        elif tag in {"script", "style", "noscript"}:
            self._in_script_like = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in {"script", "style", "noscript"}:
            self._in_script_like = False

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text or self._in_script_like:
            return
        if self._in_title:
            self.title.append(text)
        else:
            self.body.append(text)


def normalize_url(base: str, href: str):
    joined = urljoin(base, href)
    joined, _ = urldefrag(joined)
    parsed = urlparse(joined)
    if parsed.scheme not in {"http", "https"}:
        return None
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    normalized = f"{parsed.scheme}://{netloc}{path}"
    if parsed.query:
        normalized += f"?{parsed.query}"
    return normalized


def extract_document(base_url: str, html: str):
    parser = LinkParser(base_url)
    parser.feed(html)
    title = " ".join(parser.title).strip()
    body = " ".join(parser.body).strip()
    return title, body, sorted(parser.links)


def tokenize(text: str):
    return [t.lower() for t in TOKEN_RE.findall(text)]
