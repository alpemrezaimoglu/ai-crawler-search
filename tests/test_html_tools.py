from crawler_ai.html_tools import extract_document, tokenize


def test_extract_document_basic():
    html = """
    <html><head><title>Hello World</title></head>
    <body>
      <a href=\"/about\">About</a>
      <p>Simple body text.</p>
    </body></html>
    """
    title, body, links = extract_document("https://example.com", html)
    assert title == "Hello World"
    assert "Simple body text." in body
    assert "https://example.com/about" in links


def test_tokenize_basic():
    assert tokenize("Hello, AI crawler 101!") == ["hello", "ai", "crawler", "101"]
