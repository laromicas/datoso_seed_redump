"""""Actions for the Redump seed."""
from datoso_seed_redump.dats import RedumpDat, bios_dat_factory

# ruff: noqa: ERA001

actions = {
    '{dat_origin}/bios': [
        {
            'action': 'LoadDatFile',
            '_factory': bios_dat_factory,
        },
        {
            'action': 'DeleteOld',
            'folder': '{dat_destination}',
        },
        {
            'action': 'Copy',
            'folder': '{dat_destination}',
        },
        {
            'action': 'SaveToDatabase',
        },
    ],
    # "{dat_origin}/cues": [
    #     {
    #         "action": "Copy",
    #         "folder": "ToSort",
    #         "destination": "tmp/cues"
    #     }
    # ],
    '{dat_origin}/gdi': [],
    '{dat_origin}/datfile': [
        {
            'action': 'LoadDatFile',
            '_class': RedumpDat,
        },
        {
            'action': 'DeleteOld',
            'folder': '{dat_destination}',
        },
        {
            'action': 'Copy',
            'folder': '{dat_destination}',
        },
        {
            'action': 'MarkMias',
        },
        {
            'action': 'SaveToDatabase',
        },
    ],
    '{dat_origin}/sbi': [],
}

def get_actions() -> dict:
    """Get the actions dictionary."""
    return actions
