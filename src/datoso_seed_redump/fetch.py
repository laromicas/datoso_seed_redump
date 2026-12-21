"""Fetch and download DAT files."""
import logging
import os
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

from dateutil import tz
from datoso.configuration import config
from datoso.configuration.folder_helper import Folders
from datoso.errors import SeedFetchError
from datoso.helpers.download import DownloadProgress, downloader

from datoso_seed_redump import __prefix__

logger = logging.getLogger(__name__)

# OLD_MAIN_URL = 'http://redump.org'
# OLD_DOWNLOAD_URL = 'http://redump.org/downloads/'
MAIN_URL = 'https://redump.info'
DOWNLOAD_URL = 'https://redump.info/downloads/'

TYPES = ['datfile', 'cues', 'gdi', 'sbi']
NEWTYPES = [*TYPES, 'bios']

class MyHTMLParser(HTMLParser):
    """A custom HTML parser for parsing Redump HTML."""

    dats: dict | None = None
    rootpath = MAIN_URL
    types = TYPES

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """Handle the start tag of an HTML element.

        Args:
        ----
            tag (str): The name of the tag.
            attrs (dict): A dictionary of the tag's attributes.

        """
        if tag == 'a':
            taga = dict(attrs)
            if 'href' in taga:
                href = taga['href']
                hrefsplit = href.split('/')
                if len(hrefsplit) > 1 and hrefsplit[1] in self.types:
                    output = hrefsplit[1]
                    if 'bios' in href:
                        output = 'bios'
                    if output == 'datfile':
                        if config.getboolean('REDUMP', 'SerialVersion', fallback=True) and 'serial,version' not in href:
                            return
                        if not config.getboolean('REDUMP', 'SerialVersion', fallback=True) and 'serial,version' in href:
                            return
                    self.add_to_dats(output, self.rootpath+href)

    def add_to_dats(self, folder: str, href: str) -> None:
        """Add a DAT file to the dats dictionary."""
        if self.dats is None:
            self.dats = {}
        self.dats[href] = folder

def download_dats(folder_helper: Folders) -> None:
    """Download DAT files from Redump.org."""
    def download_dat(href: str, folder: str) -> None: # TODO(laromicas): change to asyncio
        download_utility = config.get('REDUMP', 'DownloadUtility', fallback='wget')
        local_filename = downloader(url=href, destination=folder_helper.dats / folder,
                                    filename_from_headers=True, downloader=download_utility, progress=progress)
        if local_filename and folder in ['datfile']:  # None: the download failed (logged by core)
            with zipfile.ZipFile(local_filename, 'r') as zip_ref:
                zip_ref.extractall(folder_helper.dats / folder)
            Path.unlink(local_filename)

    logger.info('Downloading Redump HTML')
    try:
        red = urllib.request.urlopen(DOWNLOAD_URL)  # noqa: S310
    except OSError as exc:
        msg = f'Could not reach {DOWNLOAD_URL}: {exc}'
        raise SeedFetchError(msg) from exc
    redumphtml = red.read()

    logger.info('Parsing Redump HTML')
    parser = MyHTMLParser()
    parser.feed(str(redumphtml))
    if not parser.dats:
        msg = f'No DAT links found on {DOWNLOAD_URL}; the page layout may have changed'
        raise SeedFetchError(msg)

    logger.info('Downloading new dats')
    total_dats = len(parser.dats)

    workers = int(config.get('DOWNLOAD', 'Workers', fallback=10))
    with DownloadProgress(total=total_dats, description=f'{total_dats} DAT file(s)') as progress, \
            ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(download_dat, href, folder) for href, folder in parser.dats.items()
        ]
        for future in futures:
            future.result()

    logger.info('Zipping files for backup')
    backup_daily_name = f'redump-{datetime.now(tz.tzlocal()).strftime("%Y-%m-%d")}.zip'
    with zipfile.ZipFile(folder_helper.backup / backup_daily_name, 'w') as zip_ref:
        for root, _, files in os.walk(folder_helper.dats):
            for file in files:
                zip_ref.write(Path(root) / file, arcname=Path(root).relative_to(folder_helper.dats) / file,
                              compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

def fetch() -> None:
    """Fetch and download DAT files."""
    folder_helper = Folders(seed=__prefix__, extras=NEWTYPES)
    folder_helper.clean_dats()
    folder_helper.create_all()
    download_dats(folder_helper)
