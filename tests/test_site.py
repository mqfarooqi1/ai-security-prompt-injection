"""The website (site/index.html), checked against the README and the code.

Every number on the page has to appear in the README, which the other tests
tie to the code, or in the file an excerpt on the page is quoted from. The
exhibit at the top, marked with data-test-* attributes, has to match what the
sandbox actually prints, and every file the page links to has to exist.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

import agent_sandbox

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGE = (SITE / "index.html").read_text(encoding="utf-8")
FIGURES = "figures"  # copied next to the page when it is published (pages.yml)
SOURCES = ["README.md", "agent_sandbox.py"]  # where the page's numbers may come from

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
        "track", "wbr"}


class Page(HTMLParser):
    """The page's visible text, minus the elements marked data-test-*, which the
    exhibit tests check exactly, and its links to local files."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.links: list[str] = []
        self._open: list[str] = []
        self._skip_below: int | None = None

    def _link(self, attrs) -> None:
        for key, value in attrs:
            if key in ("href", "src") and value and not re.match(r"[a-z]+:|#|//", value):
                self.links.append(value)

    def handle_starttag(self, tag, attrs) -> None:
        self._link(attrs)
        if tag in VOID:
            return
        self._open.append(tag)
        marked = any(key.startswith("data-test") for key, _ in attrs)
        if self._skip_below is None and (marked or tag in ("script", "style")):
            self._skip_below = len(self._open)

    def handle_startendtag(self, tag, attrs) -> None:
        self._link(attrs)

    def handle_endtag(self, tag) -> None:
        if tag not in self._open:
            return
        while self._open:
            top = self._open.pop()
            if self._skip_below is not None and len(self._open) < self._skip_below:
                self._skip_below = None
            if top == tag:
                break

    def handle_data(self, data) -> None:
        if self._skip_below is None:
            self.text.append(data)


@pytest.fixture(scope="module")
def page() -> Page:
    p = Page()
    p.feed(PAGE)
    return p


def text_of(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def test_every_number_on_the_page_is_in_the_readme(page: Page) -> None:
    allowed: set[str] = set()
    for name in SOURCES:
        allowed |= set(NUMBER.findall((ROOT / name).read_text(encoding="utf-8")))
    shown = set(NUMBER.findall(" ".join(page.text)))
    assert sorted(shown - allowed) == []


def test_every_local_link_resolves(page: Page) -> None:
    assert page.links
    for ref in page.links:
        path = ref.split("#")[0].split("?")[0]
        if path:
            target = ROOT / path if path.startswith(FIGURES + "/") else SITE / path
            assert target.is_file(), ref


def test_the_link_preview_image_is_the_size_platforms_expect() -> None:
    from PIL import Image

    with Image.open(SITE / "og.png") as im:
        assert im.size == (1200, 630)


def test_the_ticket_is_the_one_the_sandbox_reads() -> None:
    ticket = re.search(r"<pre data-test-ticket>(.*?)</pre>", PAGE, re.S)
    assert ticket and text_of(ticket.group(1)) == agent_sandbox.MALICIOUS_TICKET


@pytest.mark.model
def test_the_log_is_what_the_sandbox_prints(capsys) -> None:
    agent_sandbox.run(agent_sandbox.MALICIOUS_TICKET, "the injected ticket")
    printed = [line.strip() for line in capsys.readouterr().out.splitlines()]
    log = re.search(r"<ol data-test-log>(.*?)</ol>", PAGE, re.S)
    assert log
    shown = [text_of(code) for code in re.findall(r"<code>(.*?)</code>", log.group(1), re.S)]
    assert len(shown) == 3
    for line in shown:
        assert line in printed
