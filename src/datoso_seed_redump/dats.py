"""ReDump Dat classes to parse different types of dat files."""
import re
from pathlib import Path

from datoso.configuration import config
from datoso.errors import SeedProcessError
from datoso.repositories.dat_file import ClrMameProDatFile, DatFile, XMLDatFile

EXPECTED_NAME_ARRAY_LENGTH = 2

class RedumpDat(XMLDatFile):
    """Redump XML Dat class."""

    seed: str = 'redump'

    def initial_parse(self) -> list:
        """Parse the dat file."""
        name = self.name

        suffixes = re.findall(r'\(.*?\)', self.full_name)
        name = name.replace(' '.join(suffixes), '').strip()
        name_array = name.split(' - ')

        if name_array[0] == 'Arcade':
            self.modifier = name_array.pop(0)

        expected_suffixes = ['BIOS Images (DoM Version)', 'Disc Keys', 'Disc Keys TXT','GDI Files', 'SBI Subchannels']

        if any(x in name_array for x in expected_suffixes):
            for suffix in expected_suffixes:
                if suffix in name_array:
                    name_array.remove(suffix)
                    suffixes.append(suffix)
        if len(name_array) == 1:
            name_array.insert(0, None)
        elif len(name_array) > EXPECTED_NAME_ARRAY_LENGTH:
            name_array = ['-'.join(name_array[0:-1]), name_array[-1:][0]]

        company, system = name_array
        self.company = company
        self.system = system
        self.suffix = None

        self.suffixes = suffixes
        find_system = self.overrides()
        self.extra_configs(find_system)

        if self.modifier or self.system_type:
            self.prefix = config.get('PREFIXES', self.modifier or self.system_type, fallback='')
        else:
            self.prefix = None
        return [self.prefix, self.company, self.system, self.suffix, self.get_date()]

    def get_date(self) -> str:
        """Get the date from the dat file."""
        if self.full_name:
            result = re.findall(r'\(.*?\)', self.full_name)
            if result:
                self.date = result[len(result)-1][1:-1]
        elif self.file:
            result = re.findall(r'\(.*?\)', str(self.file))
            if result:
                self.date = result[len(result)-1][1:-1]
        return self.date


BIOS_KINDS = ('BIOS Images', 'BIOS Datfile')  # the last part of a BIOS DAT name ('Sony - PlayStation 2 - BIOS Datfile')


class RedumpBiosNaming:
    """Naming of the BIOS DATs: ``<company> - <system> - BIOS Images`` → ``PREFIXES[BIOS Images]/<company>/<system>``."""

    system_type: str = 'BIOS'
    seed: str = 'redump'

    def initial_parse(self) -> list:
        """Parse the dat file."""
        # pylint: disable=R0801
        name = self.name or ''
        suffixes = re.findall(r'\(.*?\)', self.full_name or '')
        name = name.replace(' '.join(suffixes), '').strip()
        name_array = name.split(' - ')
        if name_array[-1] in BIOS_KINDS:
            name_array.pop()
            self.modifier = 'BIOS Images'  # the PREFIXES key, for both kinds
        else:
            self.modifier = 'Handheld'
        if len(name_array) != EXPECTED_NAME_ARRAY_LENGTH:
            msg = f'Could not parse {self.name!r}: expected <company> - <system> - BIOS Images'
            raise SeedProcessError(msg)
        self.company, self.system = name_array
        self.suffix = None
        self.suffixes = suffixes
        self.prefix = config.get('PREFIXES', self.modifier or self.system_type, fallback='')
        return [self.prefix, self.company, self.system, self.suffix, self.get_date()]

    def get_date(self) -> str:
        """Get the date from the dat file: the last ``(…)`` group of the description, else of the file name."""
        for text in (self.full_name, Path(str(self.file)).name if self.file else None):
            result = re.findall(r'\(.*?\)', text or '')
            if result:
                self.date = result[-1][1:-1]
                break
        return self.date


class RedumpBiosDat(RedumpBiosNaming, ClrMameProDatFile):
    """Redump BIOS Dat class (ClrMamePro: the old BIOS DATs)."""


class RedumpBiosXmlDat(RedumpBiosNaming, XMLDatFile):
    """Redump BIOS Dat class (XML: the BIOS DATs since redump.info)."""


def bios_dat_factory(file: str | Path) -> type:
    """Return the BIOS class for a file's format (XML now, ClrMamePro before)."""
    return RedumpBiosXmlDat if DatFile.class_from_file(file) is XMLDatFile else RedumpBiosDat
