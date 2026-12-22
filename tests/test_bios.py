"""BIOS DATs: XML (redump.info) and ClrMamePro (older) are named PREFIXES[BIOS Images]/<company>/<system>."""
import pytest
from datoso.configuration import config
from datoso.errors import SeedProcessError

from datoso_seed_redump.dats import RedumpBiosDat, RedumpBiosXmlDat, bios_dat_factory

XML = ('<?xml version="1.0" encoding="utf-8"?>\n<datafile>\n<header>\n<name>{name}</name>\n'
       '<description>{description}</description>\n<author>redump</author>\n</header>\n'
       '<machine name="m"><rom name="r" size="1" crc="00000000"/></machine>\n</datafile>\n')
CMP = ('clrmamepro (\n\tname "{name}"\n\tdescription "{description}"\n\tauthor "redump.org"\n)\n\n'
       'game (\n\tname "m"\n\trom ( name "r" size 1 crc 00000000 )\n)\n')


@pytest.fixture(autouse=True)
def bios_prefix(monkeypatch):
    monkeypatch.setitem(config['PREFIXES'], 'BIOS Images', 'Other/BIOS Images')


def write(tmp_path, template, name, description):
    path = tmp_path / f'{description}.dat'
    path.write_text(template.format(name=name, description=description), encoding='utf-8')
    return path


def named(path):
    cls = bios_dat_factory(path)
    dat = cls(file=path, seed='redump')
    dat.load()
    return cls, dat.dict()


@pytest.mark.parametrize(('template', 'cls'), [(XML, RedumpBiosXmlDat), (CMP, RedumpBiosDat)])
def test_both_formats_are_named(tmp_path, template, cls):
    path = write(tmp_path, template, 'Sony - PlayStation - BIOS Images', 'Sony - PlayStation - BIOS Images (24) (2026-06-16)')
    found, data = named(path)
    assert found is cls
    assert (data['name'], data['path'], data['date']) == (
        'Sony - PlayStation - BIOS Images', 'Other/BIOS Images/Sony/PlayStation', '2026-06-16')


def test_bios_datfile_kind_goes_with_the_bios_images(tmp_path):
    path = write(tmp_path, XML, 'Sony - PlayStation 2 - BIOS Datfile', 'Sony - PlayStation 2 - BIOS Datfile (180) (2026-11-27)')
    _, data = named(path)
    assert (data['path'], data['date']) == ('Other/BIOS Images/Sony/PlayStation 2', '2026-11-27')


def test_an_unexpected_name_is_a_process_error(tmp_path):
    path = write(tmp_path, XML, 'Sony - PlayStation - Extra - BIOS Images', 'x (1) (2026-01-01)')
    with pytest.raises(SeedProcessError, match='Could not parse'):
        named(path)
