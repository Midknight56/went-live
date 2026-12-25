"""Show the agent's text as readable text, safely.

Everything is escaped first. Then only bold, bullet lists, number lists and http or https links are made.
Any other kind of link stays plain text. Long answers show the first 8 lines and a Show all control."""
from __future__ import annotations

import re

from markupsafe import Markup, escape

SHOWN_LINES = 8
_CODE = re.compile(r"`[^`\n]+`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MD_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")
_URL = re.compile(r"(?<![\"'>=(])\bhttps?://[^\s<>\"')\]]+")
_BULLET = re.compile(r"^\s*[-*\u2022]\s+(.*)$")
_NUMBER = re.compile(r"^\s*\d{1,3}[.)]\s+(.*)$")
_HEADING = re.compile(r"^\s*#{1,6}\s+(.*)$")


def _inline(line: str) -> str:
    """One already plain line to safe html."""
    text = str(escape(line))                       # nothing the agent wrote is trusted as markup
    links: list[str] = []

    def keep(html: str) -> str:
        links.append(html)
        return f"\x00{len(links) - 1}\x00"

    def md_link(m):
        return keep(f'<a href="{m.group(2)}" rel="noopener noreferrer">{m.group(1)}</a>')

    def bare_link(m):
        url = m.group(0).rstrip(".,;:")
        tail = m.group(0)[len(url):]
        return keep(f'<a href="{url}" rel="noopener noreferrer">{url}</a>') + tail

    def code(m):
        return keep(f'<span class="keep">{m.group(0)}</span>')    # a value between backticks never breaks across two lines

    text = _CODE.sub(code, text)
    text = _MD_LINK.sub(md_link, text)
    text = _URL.sub(bare_link, text)
    text = _BOLD.sub(lambda m: f"<strong>{m.group(1)}</strong>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: links[int(m.group(1))], text)


def _blocks(lines: list[str]) -> str:
    out: list[str] = []
    open_list = None

    def close():
        nonlocal open_list
        if open_list:
            out.append(f"</{open_list}>")
            open_list = None

    for raw in lines:
        if not raw.strip():
            close()
            continue
        bullet, number, heading = _BULLET.match(raw), _NUMBER.match(raw), _HEADING.match(raw)
        kind = "ul" if bullet else "ol" if number else None
        if kind:
            if open_list != kind:
                close()
                out.append(f"<{kind}>")
                open_list = kind
            out.append(f"<li>{_inline((bullet or number).group(1))}</li>")
        elif heading:
            close()
            out.append(f"<p><strong>{_inline(heading.group(1))}</strong></p>")
        else:
            close()
            out.append(f"<p>{_inline(raw.strip())}</p>")
    close()
    return "".join(out)


def render(text: str | None) -> Markup:
    lines = (text or "").splitlines()
    filled = [i for i, line in enumerate(lines) if line.strip()]
    if len(filled) <= SHOWN_LINES:
        return Markup(_blocks(lines))
    cut = filled[SHOWN_LINES - 1] + 1
    rest = len(filled) - SHOWN_LINES
    more = f"{rest} more line" + ("" if rest == 1 else "s")
    return Markup(_blocks(lines[:cut]) + f'<details class="show-all"><summary><span class="when-closed">Show all ({more})</span><span class="when-open">Show less</span></summary>'
                  + _blocks(lines[cut:]) + "</details>")
