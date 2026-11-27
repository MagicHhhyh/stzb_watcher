"""同步/检查武将战法派生资源；唯一源目录为 battle-engine 的 battle-config。"""
import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import game_catalog
from intelligence.snapshot import sync_snapshot, validate_snapshot_tables


def outputs(root):
    root = Path(root)
    source = root / 'battle-engine/src/main/resources/battle-config'
    snapshot = root / 'data/intelligence/client-9.2.2'
    android = root / 'astzb/battle-engine-android/src/main/resources/battle-config'
    assets = root / 'astzb/app/src/main/assets'
    result = {}
    for name in game_catalog.TABLES:
        result[snapshot / name] = (source / name).read_bytes()
        result[android / name] = (source / name).read_bytes()
    for name in ('hero_extra.json', 'skill_extra.json'):
        result[android / name] = (source / name).read_bytes()
        result[assets / ('simulator_' + name)] = (source / name).read_bytes()
    # Android 名称/图标配置也是源表的投影，不再手工维护另一份名单。
    def read(name):
        with (source / name).open(encoding='utf-8-sig', newline='') as handle:
            return list(csv.DictReader(handle))
    ledger = source / 'official_imports.json'
    official = json.loads(ledger.read_text(encoding='utf-8')) if ledger.exists() else None
    if ledger.exists():
        result[android / 'official_imports.json'] = ledger.read_bytes()
    catalog = game_catalog.project_browser_catalog(read('hero_table.csv'), read('skill_table.csv'), official)
    fields = ('iconId', 'type', 'name', 'uniqueName', 'country', 'quality')
    heroes = {key: {name: row[name] for name in fields} for key, row in catalog['heroes'].items()}
    for name, value in (('herocfg.json', heroes), ('skillcfg.json', catalog['skills'])):
        result[assets / name] = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')
    return result


def synchronize(root=ROOT, write=False):
    root = Path(root)
    source = root / 'battle-engine/src/main/resources/battle-config'
    validate_snapshot_tables(source)
    expected = outputs(root)
    drift = [path for path, data in expected.items() if not path.exists() or path.read_bytes() != data]
    snapshot = root / 'data/intelligence/client-9.2.2'
    manifest_path = snapshot / 'manifest.json'
    try:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        entries = {item['target']: item for item in manifest['files']}
        checksums = (snapshot / 'checksums.sha256').read_text(encoding='utf-8').splitlines()
        metadata_valid = all(
            entries[name]['sha256'] == hashlib.sha256(expected[snapshot / name]).hexdigest()
            and entries[name]['bytes'] == len(expected[snapshot / name])
            and f"{entries[name]['sha256']}  {name}" in checksums
            for name in game_catalog.TABLES
        )
        metadata_valid = metadata_valid and all(
            (snapshot / name).is_file()
            and hashlib.sha256((snapshot / name).read_bytes()).hexdigest() == item['sha256']
            and f"{item['sha256']}  {name}" in checksums
            for name, item in entries.items()
        )
    except (OSError, ValueError, KeyError, TypeError):
        metadata_valid = False
    metadata_drift = [] if metadata_valid else [manifest_path, snapshot / 'checksums.sha256']
    if write and (drift or metadata_drift):
        if metadata_drift or any(path.parent == snapshot for path in drift):
            # 更新快照时同步更新校验和与版本清单，不留下无法验证的文件。
            sync_snapshot(source, snapshot, datetime.now().astimezone().isoformat(timespec='seconds'))
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            for item in manifest['files']:
                if item['target'] in game_catalog.TABLES:
                    item['source'] = (source / item['target']).relative_to(root).as_posix()
            manifest_path.write_bytes((json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
        for path in drift:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected[path])
    return drift + metadata_drift


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='只检查派生副本是否与源表一致（默认）')
    mode.add_argument('--sync', action='store_true', help='更新情报快照和 Android 构建资源')
    args = parser.parse_args(argv)
    try:
        drift = synchronize(write=args.sync)
    except (OSError, ValueError, KeyError) as error:
        print(f'配置检查失败: {error}', file=sys.stderr)
        return 1
    for path in drift:
        print(('已同步: ' if args.sync else '配置偏差: ') + str(path.relative_to(ROOT)))
    if not drift:
        print('武将/战法派生配置与唯一源表一致')
    return 0 if args.sync or not drift else 1


if __name__ == '__main__':
    raise SystemExit(main())
