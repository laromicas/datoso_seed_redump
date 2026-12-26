"""The definition of the seed."""
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

from datoso.seed import (
    DatInfo,
    DownloadError,
    Export,
    FetchContext,
    NameContext,
    NameParts,
    SeedDefinition,
    SeedFetchError,
    SeedOption,
    SeedProcessError,
    Source,
    last_group,
    split_name,
)

from datoso_seed_redump import __description__, __version__

SITE = 'https://redump.info'
PAGE = f'{SITE}/downloads/'
FOLDERS = ('datfile', 'cues', 'gdi', 'sbi', 'bios')
ALL = 'all'
ZIPPED = 'datfile'  # its DATs come in zips; the other folders keep the files as they come

GROUP = re.compile(r'\(.*?\)')
KINDS = ('BIOS Images (DoM Version)', 'Disc Keys', 'Disc Keys TXT', 'GDI Files', 'SBI Subchannels')
BIOS_KINDS = ('BIOS Images', 'BIOS Datfile')  # the last part of a BIOS DAT name


def _parts(dat: DatInfo) -> tuple[list[str], list[str]]:
    """Return the parts of the name, and the ``(…)`` groups of the description."""
    groups = GROUP.findall(dat.full_name or '')
    return split_name((dat.name or '').replace(' '.join(groups), '')), groups


def _date(dat: DatInfo) -> str | None:
    return last_group(dat.full_name) or last_group(dat.file.name)


def name_disc(dat: DatInfo, _ctx: NameContext) -> NameParts:
    """Name a disc DAT: ``[Arcade - ]<company> - <system>[ - <kind>]``."""
    parts, tags = _parts(dat)
    modifier = parts.pop(0) if parts[0] == 'Arcade' else None
    tags += [kind for kind in KINDS if kind in parts]
    parts = [part for part in parts if part not in KINDS]
    if not parts:
        msg = f'Could not parse {dat.name!r}: expected <company> - <system>'
        raise SeedProcessError(msg)
    return NameParts(company='-'.join(parts[:-1]) or None, system=parts[-1], modifier=modifier, tags=tuple(tags),
                     date=_date(dat))


def name_bios(dat: DatInfo, _ctx: NameContext) -> NameParts:
    """Name a BIOS DAT: ``<company> - <system> - BIOS Images``."""
    parts, _ = _parts(dat)
    if len(parts) != 3 or parts[-1] not in BIOS_KINDS:  # noqa: PLR2004
        msg = f'Could not parse {dat.name!r}: expected <company> - <system> - BIOS Images'
        raise SeedProcessError(msg)
    return NameParts(company=parts[0], system=parts[1], modifier='BIOS Images', system_type='BIOS', date=_date(dat))


class LinksParser(HTMLParser):
    """The download links of the page, by folder."""

    def __init__(self) -> None:
        """Start with no links."""
        super().__init__()
        self.links: dict[str, str] = {}  # URL → folder
        self.datfiles: dict[str, dict[bool, str]] = {}  # system → {has serial,version: href}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Take the links ``/<folder>/…``."""
        href = dict(attrs).get('href') or ''
        parts = href.split('/')
        if tag != 'a' or len(parts) < 2 or parts[1] not in FOLDERS:  # noqa: PLR2004
            return
        folder = 'bios' if 'bios' in href else parts[1]
        if folder == ZIPPED:
            system = parts[2] if len(parts) > 2 else href  # noqa: PLR2004
            self.datfiles.setdefault(system, {})['serial,version' in href] = href
        else:
            self.links[SITE + href] = folder

    def result(self, *, serial: bool) -> dict[str, str]:
        """Return every link; ``serial``: of the two DATs of a system, the one with serials, if the page has it."""
        chosen = (hrefs.get(serial) or hrefs[not serial] for hrefs in self.datfiles.values())
        return {**{SITE + href: ZIPPED for href in chosen}, **self.links}


def fetch(ctx: FetchContext) -> None:
    """Download the chosen links of the downloads page."""
    names = {one.strip().lower() for one in (ctx.settings.get('download') or ALL).split(',')} - {''}
    if unknown := names - {*FOLDERS, ALL}:
        ctx.log.warning('redump has no %s; there is: %s', ', '.join(sorted(unknown)), ', '.join(FOLDERS))
    chosen = FOLDERS if ALL in names else [folder for folder in FOLDERS if folder in names]
    if not chosen:
        msg = f'REDUMP.download has none of: {", ".join((*FOLDERS, ALL))}'
        raise SeedFetchError(msg)
    page = LinksParser()
    page.feed(ctx.read(PAGE).decode('utf-8', 'replace'))
    links = page.result(serial=ctx.settings.boolean('SerialVersion', default=True))
    if not links:
        msg = f'No DAT links found on {PAGE}; the page layout may have changed'
        raise SeedFetchError(msg)
    if ALL not in names:
        links = {url: folder for url, folder in links.items() if folder in chosen}
        for folder in chosen:
            ctx.covered(folder)

    def download(url: str, folder: str) -> None:
        try:
            if folder == ZIPPED:
                ctx.extract(ctx.download(url), folder)
            else:
                ctx.download(url, into=folder)
        except (DownloadError, SeedFetchError) as exc:
            errors.append((folder, exc))
    errors: list[tuple[str, Exception]] = []
    with ThreadPoolExecutor(max_workers=ctx.workers) as pool:
        list(pool.map(download, links, links.values()))
    for folder, error in errors:
        ctx.failed(folder, error, keep_new=True)


BY_REDUMP = {'key': 'url', 'operator': 're', 'value': r'redump\.(org|info)'}
IS_BIOS = {'key': 'description', 'operator': 're', 'value': r'BIOS (Images|Datfile)(?! \(DoM Version\))'}

SEED = SeedDefinition(
    name='redump', prefix='redump', description=__description__, version=__version__,
    fetch=fetch,
    sources=(
        Source(folder='datfile', namer=name_disc, mia=True, discs=True),
        Source(folder='bios', namer=name_bios, resolve=False),
    ),
    rules=(
        {'name': 'Redump BIOS', 'priority': 60, 'source': 'bios', 'rules': [BY_REDUMP, IS_BIOS]},
        {'name': 'Redump BIOS (ClrMamePro)', 'priority': 60, 'source': 'bios',
         'rules': [{'key': 'author', 'operator': 'contains', 'value': 'redump.org'}, IS_BIOS]},
        {'name': 'Redump', 'priority': 50, 'source': 'datfile', 'rules': [BY_REDUMP]},
    ),
    options=(
        SeedOption('-do', '--download', kind=list, choices=(*FOLDERS, ALL), config='download',
                   help='What to download'),
        SeedOption('-dl', '--downloader', choices=('requests', 'wget', 'curl', 'aria2c'),
                   config='PrefferDownloadUtility', help='Select downloader utility'),
    ),
    exports=(Export('Cues', 'cues/*.zip', exclude=('IBM*',), mode='mirror'),),
)
