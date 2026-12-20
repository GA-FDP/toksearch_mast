# Copyright 2024 General Atomics
# Licensed under the Apache License, Version 2.0.
"""setup_environment convenience for the MAST device."""


def setup_environment(*args, **kwargs):
    """Call ``fdp.setup_environment`` with the given arguments.

    No device is forced, so the default device is left as configured.
    MastSignal reads the ``FDP_DEV_MAST_*`` variables that fdp exports for
    every installed device, so mast does not need to be the default. Pass
    ``device="mast"`` only to make mast the default for this process.
    """
    from fdp import setup_environment as _se
    return _se(*args, **kwargs)
