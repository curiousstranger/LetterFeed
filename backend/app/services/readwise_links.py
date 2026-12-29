import re

"""Point Readwise summary emails' links at the Reader app.

Current opens https links in its own web view, so read.readwise.io links never
reach the Reader app, although iOS hands them over from other clients. Reader's
own URL scheme can only be opened by the app.

Article titles in those emails link to wise.readwise.io/save, which saves the
article again and resets its saved date. Each is followed by an "Open" link to
the same document, so the title takes that link's document ID.
"""

# Readwise's minified HTML can omit the space before an attribute.
_HREF = re.compile(
    r"""((?<![\w-])href\s*=\s*)(["'])(.*?)\2""", re.IGNORECASE | re.DOTALL
)
_READ_URL = re.compile(r"https://read\.readwise\.io/read/([0-9a-z]{26})")
_SAVE_URL_PREFIX = "https://wise.readwise.io/save?url="


def link_to_reader_app(html: str) -> str:
    """Rewrite Reader document links, and the titles paired with them.

    A save link changes only if the very next href is a document link; any other
    save link is for an article that isn't in the library yet. Everything else
    is returned byte for byte.
    """
    if not html or "readwise.io/" not in html:
        return html

    hrefs = list(_HREF.finditer(html))
    ids = [_READ_URL.fullmatch(m.group(3).strip()) for m in hrefs]
    out = []
    end = 0
    for i, m in enumerate(hrefs):
        doc = ids[i]
        if doc is None and m.group(3).strip().startswith(_SAVE_URL_PREFIX):
            doc = ids[i + 1] if i + 1 < len(ids) else None
        if doc is None:
            continue
        out.append(html[end : m.start(3)])
        out.append(f"wiseread://read/{doc.group(1)}")
        end = m.end(3)
    out.append(html[end:])
    return "".join(out)
