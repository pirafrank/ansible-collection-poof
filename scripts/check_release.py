# Copyright (c) 2026 Francesco Pira
# GNU General Public License v3.0+ (see LICENSE)
"""Reject release tags that disagree with collection metadata."""
import os
from pathlib import Path
import sys

import yaml


def check_release(ref, version):
    if ref.startswith('refs/tags/') and ref != 'refs/tags/v' + version:
        raise ValueError(f'Release tag {ref!r} must equal refs/tags/v{version}')


if __name__ == '__main__':
    metadata = yaml.safe_load(Path('galaxy.yml').read_text())
    try:
        check_release(os.environ.get('GITHUB_REF', ''), str(metadata['version']))
    except ValueError as error:
        sys.exit(str(error))
