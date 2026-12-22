# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Recipe and technique markers: ``[RECIPE:CODE]``, ``[TECH:CODE:shown text]``.

Same syntax as ``MARKER_TEXT`` and ``parse_markers()`` in ``display.php``.
"""

from __future__ import annotations

import re
from html import unescape

# Groups: kind, code, shown text (None if absent). The text is HTML and stays
# within one block, so that an unclosed marker does not swallow what follows.
REF_RE = re.compile(
    r"\[(RECIPE|TECH):([A-Z0-9_]+)"
    r"(?::((?:(?!</(?:p|li|h[1-6])>)[^\]])*))?\]",
    re.IGNORECASE,
)


def ref_text(match: re.Match) -> str:
    """Return the shown text (HTML) of a REF_RE match, "" if absent or blank."""
    text = match[3] or ""
    return text if unescape(re.sub(r"<[^>]*>", "", text)).strip() else ""


def make_ref(kind: str, code: str, text: str = "") -> str:
    """Build a marker; *text* is plain text, brackets become parentheses."""
    text = " ".join(text.replace("[", "(").replace("]", ")").split())
    return f"[{kind}:{code}:{text}]" if text else f"[{kind}:{code}]"
