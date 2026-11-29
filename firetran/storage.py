"""Where each fire's work is kept: ~/FIRETRAN/<fire code>/ (project.json and outputs)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .protocol import Project


def data_dir() -> Path:
    base = Path(os.environ.get('FIRETRAN_DATA_DIR') or Path.home() / 'FIRETRAN')
    base.mkdir(parents=True, exist_ok=True)
    return base


def fire_dir(project: Project) -> Path:
    d = data_dir() / project.code
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(project: Project) -> Path:
    path = fire_dir(project) / 'project.json'
    path.write_text(json.dumps(project.to_dict(), indent=2, ensure_ascii=False),
                    encoding='utf-8')
    return path


def rename_fire(project: Project, old_code: str) -> Path:
    """Move the folder of a fire after its code changed (before it has results), and
    the paths of its files with it."""
    import shutil
    old, new = data_dir() / old_code, data_dir() / project.code
    shutil.move(str(old), str(new))
    for attr in ('perimeter_file', 'mask_file'):
        p = getattr(project, attr)
        if p and Path(p).parent == old:
            setattr(project, attr, str(new / Path(p).name))
    save(project)
    return new


def list_projects() -> list[Path]:
    return sorted(p for p in data_dir().glob('*/project.json'))


def load(path: Path) -> Project:
    # utf-8-sig: also reads files saved with a BOM (Windows editors, PowerShell)
    return Project.from_dict(json.loads(Path(path).read_text(encoding='utf-8-sig')))
