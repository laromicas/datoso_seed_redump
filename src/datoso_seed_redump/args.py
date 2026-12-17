"""Argument parser for Redump seed."""
from datoso.commands.options import SeedOption
from datoso.configuration import config

OPTIONS = [
    SeedOption('-dl', '--downloader', choices=['wget', 'curl', 'aria2c', 'urllib'], config='DownloadUtility',
               help='Select downloader utility'),
]


def init_config() -> None:
    """Initialize the configuration."""
    if not config.has_section('REDUMP'):
        config['REDUMP'] = {
            'DownloadUtility': 'wget',
            'SerialVersion': 'true',
        }
