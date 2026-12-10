"""Garage 5060 local model launcher."""
import os


def setting(name, default=None):
    """Prefer GRX settings while accepting paths from earlier GRTX installs."""
    return os.environ.get(f"GRX_{name}", os.environ.get(f"GRTX_{name}", default))
