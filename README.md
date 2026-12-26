![Datoso](https://github.com/laromicas/datoso/blob/master/bearlogo.png)

# Datoso Seed Redump

Datoso is a WIP Python command line tool to download and organize your Dat Roms.
As today the tool supports dat-omatic, redump, and translated-english dats.
It merges all the dats in a tree folder structure thought to use with Emulators rather than dats.
The dat file format must be compatible with [ROMVault](https://www.romvault.com/).

Redump.org is a disc preservation database and internet community dedicated to collecting precise and accurate information about every video game ever released on optical media of any system.

## Installation

Datoso requires python 3.11+.

Use pip (recommended to use a virtual environment):
If you only need this plugin you can install it directly

``` bash
pip install datoso_seed_redump

```

## Usage

```bash
datoso redump --fetch --process         # everything
datoso redump -f -p -do datfile,bios    # only these parts: datfile, cues, gdi, sbi, bios
datoso config --set REDUMP.download datfile,bios   # always
```

Check [Datoso](https://github.com/laromicas/datoso) for usage.


## TODO

-   Tests

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.
Please make sure to update tests as appropriate.

## License

[MIT](https://choosealicense.com/licenses/mit/)
