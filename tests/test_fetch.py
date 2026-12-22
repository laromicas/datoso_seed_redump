"""Fetch failures reach core as SeedFetchError (no network: urlopen and the downloader are faked)."""
import io
import urllib.error
from types import SimpleNamespace

import pytest
from datoso.errors import SeedFetchError

from datoso_seed_redump import fetch


@pytest.fixture
def folders(tmp_path):
    folder = SimpleNamespace(dats=tmp_path / 'dats', backup=tmp_path / 'backup')
    for path in (folder.dats, folder.backup, folder.dats / 'cues'):
        path.mkdir(parents=True)
    return folder


def page(html: str):
    return lambda url: io.BytesIO(html.encode())


def test_unreachable_site_is_a_fetch_error(monkeypatch, folders):
    def offline(url):
        raise urllib.error.URLError('Name or service not known')
    monkeypatch.setattr(fetch.urllib.request, 'urlopen', offline)
    with pytest.raises(SeedFetchError, match='Could not reach https://redump.info/downloads/'):
        fetch.download_dats(folders)


def test_page_without_dat_links_is_a_fetch_error(monkeypatch, folders):
    monkeypatch.setattr(fetch.urllib.request, 'urlopen', page('<html><a href="/about/">About</a></html>'))
    with pytest.raises(SeedFetchError, match='No DAT links found'):
        fetch.download_dats(folders)


def test_dat_links_are_downloaded(monkeypatch, folders):
    monkeypatch.setattr(fetch.urllib.request, 'urlopen', page('<a href="/cues/psx/">PSX cues</a>'))
    downloaded = []

    def fake_downloader(url, destination, **kwargs):
        downloaded.append((url, destination))
        (destination / 'psx.zip').write_bytes(b'')
    monkeypatch.setattr(fetch, 'downloader', fake_downloader)
    fetch.download_dats(folders)
    assert downloaded == [('https://redump.info/cues/psx/', folders.dats / 'cues')]
    assert len(list(folders.backup.glob('redump-*.zip'))) == 1



def test_a_failed_datfile_download_does_not_stop_the_others(monkeypatch, folders):
    """Core's downloader returns None for a failed file; the other downloads are kept (and processed)."""
    (folders.dats / 'datfile').mkdir()
    monkeypatch.setattr(fetch.urllib.request, 'urlopen',
                        page('<a href="/datfile/psx/serial,version">PSX</a><a href="/cues/psx/">PSX cues</a>'))
    requested = []

    def fake_downloader(url, destination, **kwargs):
        requested.append(url)
        if 'datfile' in url:
            return None
        (destination / 'psx.zip').write_bytes(b'')
        return destination / 'psx.zip'
    monkeypatch.setattr(fetch, 'downloader', fake_downloader)
    fetch.download_dats(folders)
    assert sorted(requested) == ['https://redump.info/cues/psx/', 'https://redump.info/datfile/psx/serial,version']
    assert (folders.dats / 'cues' / 'psx.zip').exists()


def links(html: str) -> dict:
    parser = fetch.MyHTMLParser()
    parser.feed(html)
    parser.resolve_datfiles()
    return parser.dats or {}


PLAIN = '<a href="/datfile/psx">PSX</a><a href="/datfile/ps2">PS2</a>'
BOTH = '<a href="/datfile/psx">PSX</a><a href="/datfile/psx/serial,version">PSX serial</a>'


def test_plain_datfile_links_are_used_when_there_is_no_serial_version_link():
    """redump.info dropped the serial,version links (2026-10): the plain ones must still be downloaded."""
    assert links(PLAIN) == {'https://redump.info/datfile/psx': 'datfile', 'https://redump.info/datfile/ps2': 'datfile'}


@pytest.mark.parametrize(('serial', 'expected'), [
    ('true', 'https://redump.info/datfile/psx/serial,version'),
    ('false', 'https://redump.info/datfile/psx'),
])
def test_serial_version_setting_picks_one_link_per_system(monkeypatch, serial, expected):
    monkeypatch.setattr(fetch.config, 'getboolean', lambda section, option, fallback=None: serial == 'true')
    assert links(BOTH) == {expected: 'datfile'}


def test_bios_links_are_collected():
    assert links('<a href="/bios/PSX">PSX BIOS</a><a href="/cues/psx">cues</a>') == {
        'https://redump.info/bios/PSX': 'bios', 'https://redump.info/cues/psx': 'cues'}
