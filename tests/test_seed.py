"""The 2.0 definition: golden files, namers, links, and a whole run with no network."""
import json
from pathlib import Path

import pytest
from datoso.seed import DatInfo, SeedProcessError
from datoso.testing import check_definition, golden, name_info, run_offline

from datoso_seed_redump.seed import SEED, LinksParser

TESTS = Path(__file__).parent
FETCH = TESTS / 'fixtures' / 'fetch'


def test_definition():
    assert check_definition(SEED) == []


def test_golden(update_golden):
    assert golden(SEED, TESTS / 'golden', update=update_golden) == []


def test_run(tmp_path):
    run = run_offline(SEED, FETCH, tmp_path)
    assert (run.fetched.result, run.processed.exit_code) == ('ok', 0)
    assert sorted({file.split('/')[0] for file in run.downloaded}) == ['bios', 'cues', 'datfile', 'sbi']
    assert run.placed == [
        'Consoles/Nintendo/GameCube/Discs/Nintendo - GameCube - Datfile (2022) (2026-12-20 22-35-38).dat',
        'Consoles/Sony/PlayStation/Discs/Sony - PlayStation - Datfile (10992) (2026-12-21 19-15-38).dat',
        'Other/BIOS Images/Sony/PlayStation/Sony - PlayStation - BIOS Images (24) (2026-06-16).dat',
    ]


def test_a_failed_link_keeps_the_other_dats(tmp_path):
    data = json.loads((FETCH / 'responses.json').read_text(encoding='utf-8'))
    for answer in data['responses']:
        if answer['url'].endswith('datfile/GC'):
            answer['status'] = 404
        if answer.get('body'):
            answer['body'] = str(FETCH / answer['body'])
    (tmp_path / 'site').mkdir()
    (tmp_path / 'site' / 'responses.json').write_text(json.dumps(data), encoding='utf-8')
    run = run_offline(SEED, tmp_path / 'site', tmp_path)
    assert run.fetched.result == 'partial'
    assert list(run.fetched.coverage.failed) == ['datfile']
    assert [file for file in run.placed if 'PlayStation - Datfile' in file]


def named(name, source='datfile', full_name=None):
    parts, calculated = name_info(SEED, DatInfo(name, full_name or f'{name} - Datfile (1) (2026-01-02 03-04-05)'), source)
    return parts, calculated.path


def test_disc_names():
    assert named('Arcade - Sega - Naomi')[0].modifier == 'Arcade'
    assert named('Sony - PlayStation 3 - Disc Keys')[0].tags[-1] == 'Disc Keys'
    assert named('A - B - System')[0].company == 'A-B'
    assert named('Sony - PlayStation')[0].date == '2026-01-02 03-04-05'
    with pytest.raises(SeedProcessError):
        named('Disc Keys')


@pytest.mark.parametrize('kind', ['BIOS Images', 'BIOS Datfile'])
def test_bios_names(kind):
    assert named(f'Sony - PlayStation 2 - {kind}', 'bios')[1] == 'Other/BIOS Images/Sony/PlayStation 2'
    with pytest.raises(SeedProcessError):
        named('Sony - PlayStation 2', 'bios')


def test_links():
    page = LinksParser()
    page.feed('<a href="/datfile/PSX">x</a><a href="/datfile/PSX/serial,version">x</a><a href="/datfile/GC">x</a>'
              '<a href="/datfile/PSX-bios">x</a><a href="/cues/PSX">x</a><a href="/disc/1">x</a><a>x</a><b href="/cues/1">')
    site = 'https://redump.info'
    other = {f'{site}/datfile/PSX-bios': 'bios', f'{site}/cues/PSX': 'cues', f'{site}/datfile/GC': 'datfile'}
    assert page.result(serial=True) == {f'{site}/datfile/PSX/serial,version': 'datfile', **other}
    assert page.result(serial=False) == {f'{site}/datfile/PSX': 'datfile', **other}


def test_only_the_chosen_parts(tmp_path):
    def run(download):
        return run_offline(SEED, FETCH, tmp_path, {('REDUMP', 'download'): download})
    first = run('datfile, other')
    assert {file.split('/')[0] for file in first.downloaded} == {'datfile'}
    both = run('bios')
    assert {file.split('/')[0] for file in both.downloaded} == {'datfile', 'bios'}
    assert 'Missing' not in [str(one.action) for one in both.processed.results]
    assert set(both.placed) > set(first.placed)
    assert run('other').fetched.result == 'failed'
