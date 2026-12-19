"""Render and sanitize Markdown for the local reader."""

import posixpath
import re
from urllib.parse import quote, unquote, urlencode, urlsplit

import bleach
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from mdreader.files import IMAGE_EXTENSIONS, MARKDOWN_EXTENSIONS

TAGS = {
    "a", "p", "br", "hr", "strong", "em", "s", "blockquote", "ul", "ol",
    "li", "pre", "code", "span", "h1", "h2", "h3", "h4", "h5", "h6",
    "table", "thead", "tbody", "tr", "th", "td", "img", "input",
}
ATTRIBUTES = {
    "a": ["href", "title"], "img": ["src", "alt", "title"], "blockquote": ["class"],
    "code": ["class"], "span": ["class"], "li": ["class"], "ul": ["class"],
    "input": ["type", "checked", "disabled", "class"],
    **{f"h{i}": ["id"] for i in range(1, 7)},
}


def _highlight(code: str, language: str, _attrs: str) -> str:
    try:
        lexer = get_lexer_by_name(language)
    except ClassNotFound:
        return ""
    return highlight(code, lexer, HtmlFormatter(nowrap=True))


def _local_url(value: str, document: str, *, image: bool, root: str) -> str:
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return value
    if not parts.path:
        return value
    path = posixpath.normpath(posixpath.join(posixpath.dirname(document), unquote(parts.path)))
    if path == ".." or path.startswith(("../", "/")):
        return ""
    suffix = posixpath.splitext(path)[1].lower()
    if image and suffix in IMAGE_EXTENSIONS:
        params = {"path": path}
        if root != "0":
            params["root"] = root
        return "/api/image?" + urlencode(params)
    if not image and suffix in MARKDOWN_EXTENSIONS:
        params = {"file": path}
        if root != "0":
            params["root"] = root
        return "/?" + urlencode(params) + (f"#{quote(unquote(parts.fragment))}" if parts.fragment else "")
    return ""


def render(markdown: str, document: str, *, root: str = "0") -> str:
    """Convert Markdown to safe HTML and resolve local document links."""
    parser = MarkdownIt("commonmark", {"html": False, "highlight": _highlight})
    parser.enable(["table", "strikethrough"])
    parser.use(tasklists_plugin)
    tokens = parser.parse(markdown)
    seen: set[str] = set()
    for index, token in enumerate(tokens):
        if token.type == "blockquote_open" and index + 2 < len(tokens):
            inline = tokens[index + 2]
            children = inline.children or []
            if (tokens[index + 1].type == "paragraph_open" and inline.type == "inline"
                    and children and children[0].type == "text"):
                marker = re.fullmatch(r"\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", children[0].content)
                if marker and (len(children) == 1 or children[1].type == "softbreak"):
                    kind = marker.group(1).lower()
                    token.attrSet("class", f"markdown-alert markdown-alert-{kind}")
                    opening = Token("strong_open", "strong", 1)
                    label = Token("text", "", 0)
                    label.content = kind.capitalize()
                    closing = Token("strong_close", "strong", -1)
                    remainder = children[1:]
                    if remainder:
                        remainder[0].type = "hardbreak"
                        remainder[0].tag = "br"
                    inline.children = [opening, label, closing, *remainder]
        if token.type == "heading_open":
            children = tokens[index + 1].children or []
            content = "".join(
                child.content for child in children
                if child.type in {"text", "code_inline", "image"}
            )
            slug = re.sub(r"[^\w\- ]", "", content.lower()).strip().replace(" ", "-")
            slug = slug or "section"
            candidate = slug
            count = 1
            while candidate in seen:
                candidate = f"{slug}-{count}"
                count += 1
            seen.add(candidate)
            token.attrSet("id", candidate)
        if token.children:
            for child in token.children:
                if child.type in {"link_open", "image"}:
                    attr = "src" if child.type == "image" else "href"
                    value = child.attrGet(attr)
                    if isinstance(value, str) and value:
                        child.attrSet(attr, _local_url(value, document, image=child.type == "image", root=root))
    html = parser.renderer.render(tokens, parser.options, {})
    return bleach.clean(html, tags=TAGS, attributes=ATTRIBUTES, protocols={"http", "https", "mailto"}, strip=True)
