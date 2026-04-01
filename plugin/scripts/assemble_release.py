#!/usr/bin/env python3
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

IGNORE = shutil.ignore_patterns('__pycache__', '.DS_Store', 'tests')


def count_files(root: Path):
    return sum(1 for p in root.rglob('*') if p.is_file()) if root.exists() else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument('--clean', action='store_true')
    args = ap.parse_args()

    root = Path(args.root).resolve()
    plugin_src = root / 'plugin'
    skill_src = root / 'skill' / 'bridgefire-core'
    release_root = root / 'release'
    plugin_out = release_root / 'plugin-package' / 'bridgefire-core'
    skill_out = release_root / 'skill-package' / 'bridgefire-core'

    if args.clean and release_root.exists():
        shutil.rmtree(release_root)

    plugin_out.parent.mkdir(parents=True, exist_ok=True)
    skill_out.parent.mkdir(parents=True, exist_ok=True)

    if plugin_out.exists():
        shutil.rmtree(plugin_out)
    if skill_out.exists():
        shutil.rmtree(skill_out)

    shutil.copytree(plugin_src, plugin_out, ignore=IGNORE)
    shutil.copytree(skill_src, skill_out, ignore=IGNORE)

    manifest = {
        'generated_at': datetime.now().astimezone().isoformat(timespec='seconds'),
        'root': str(root),
        'plugin_source': str(plugin_src),
        'skill_source': str(skill_src),
        'plugin_output': str(plugin_out),
        'skill_output': str(skill_out),
        'plugin_file_count': count_files(plugin_out),
        'skill_file_count': count_files(skill_out)
    }
    with open(release_root / 'build-manifest.json', 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write('\n')

    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
