import uuid

import pytest

from app.core.config import Settings
from app.crud.entries import create_entry
from app.crud.newsletters import create_newsletter
from app.routers import entries as entries_router
from app.schemas.entries import EntryCreate
from app.schemas.newsletters import NewsletterCreate
from app.services import feed_generator
from app.services.readwise_links import link_to_reader_app

ID_1 = "01aaaaaaaaaaaaaaaaaaaaaaaa"
ID_2 = "01bbbbbbbbbbbbbbbbbbbbbbbb"
SAVE = "https://wise.readwise.io/save?url=https%3A//example.com/a%3Fb%3Dc"
ARCHIVE = f"https://readwise.io/archive/{ID_1}"


def _read(doc_id):
    return f"https://read.readwise.io/read/{doc_id}"


def test_title_and_open_go_to_the_app_and_archive_is_unchanged():
    """The title takes the ID of the Open link that follows it."""
    html = (
        f'<a class="titleLink"href="{SAVE}">T</a><p>&nbsp;S</p>'
        f'<a href="{_read(ID_1)}">Open</a><a href="{ARCHIVE}">Archive</a>'
        f"<a href='{_read(ID_2)}'>T2</a><a href='{_read(ID_2)}'>Open</a>"
    )

    assert link_to_reader_app(html) == (
        f'<a class="titleLink"href="wiseread://read/{ID_1}">T</a><p>&nbsp;S</p>'
        f'<a href="wiseread://read/{ID_1}">Open</a><a href="{ARCHIVE}">Archive</a>'
        f"<a href='wiseread://read/{ID_2}'>T2</a>"
        f"<a href='wiseread://read/{ID_2}'>Open</a>"
    )


@pytest.mark.parametrize(
    "html",
    [
        "",
        '<a href="https://example.com/">x</a>',
        # Not in the library: there is no document to open.
        f'<a href="{SAVE}">save</a>',
        f'<a href="{SAVE}">save</a><a href="https://example.com/">x</a>',
        '<a href="https://read.readwise.io/home">home</a>',
        f"<p>{_read(ID_1)}</p>",
        f'<a data-href="{_read(ID_1)}">x</a>',
    ],
)
def test_leaves_other_links_unchanged(html):
    """Only document links and the titles paired with them change."""
    assert link_to_reader_app(html) == html


def test_save_link_does_not_borrow_a_later_articles_id():
    """An unpaired save link must not open the next article instead."""
    html = (
        f'<a href="{SAVE}">1</a><a href="{SAVE}">2</a><a href="{_read(ID_2)}">Open</a>'
    )

    assert link_to_reader_app(html) == (
        f'<a href="{SAVE}">1</a><a href="wiseread://read/{ID_2}">2</a>'
        f'<a href="wiseread://read/{ID_2}">Open</a>'
    )


@pytest.mark.parametrize("enabled", [False, True])
def test_setting_controls_feed_and_entry_page(db_session, client, monkeypatch, enabled):
    """Both views follow LETTERFEED_READWISE_APP_LINKS; the stored body doesn't."""
    monkeypatch.delenv("LETTERFEED_READWISE_APP_LINKS", raising=False)
    assert Settings(_env_file=None).readwise_app_links is False
    monkeypatch.setenv("LETTERFEED_READWISE_APP_LINKS", str(enabled).lower())
    configured = Settings(_env_file=None)
    monkeypatch.setattr(feed_generator, "settings", configured)
    monkeypatch.setattr(entries_router, "settings", configured)
    newsletter = create_newsletter(
        db_session,
        NewsletterCreate(name="R", sender_emails=[f"{uuid.uuid4()}@example.com"]),
    )
    body = f'<a href="{SAVE}">T</a><a href="{_read(ID_1)}">Open</a>'
    entry = create_entry(
        db_session,
        EntryCreate(subject="S", body=body, message_id=f"<{uuid.uuid4()}@t>"),
        newsletter.id,
    )

    feed = feed_generator.generate_feed(db_session, newsletter.id).decode()
    page = client.get(f"/entries/{entry.id}").text

    expected = 2 if enabled else 0
    assert feed.count(f"wiseread://read/{ID_1}") == expected
    assert page.count(f"wiseread://read/{ID_1}") == expected
    assert entry.body == body
