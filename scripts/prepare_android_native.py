"""Windows 无符号链接权限时，在忽略的构建目录准备 native 依赖副本。"""
import argparse
import shutil
import subprocess
from pathlib import Path


def prepare(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError('构建副本必须独立于源目录')
    if not (source / 'Android.mk').is_file():
        raise ValueError('native 子模块尚未初始化')
    shutil.copytree(source, destination, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git'))
    repositories = [entry.parent for entry in source.rglob('.git')]
    links = []
    for repository in repositories:
        result = subprocess.run(['git', '-C', str(repository), 'ls-files', '-s', '-z'],
                                capture_output=True, check=True)
        for entry in result.stdout.decode('utf-8').split('\0'):
            if not entry.startswith('120000 '):
                continue
            path = repository / entry.split('\t', 1)[1]
            copied = destination / path.relative_to(source)
            # 从 Git 对象读取链接目标，兼容源工作区是真链接或普通文本的两种情况。
            oid = entry.split()[1]
            target = subprocess.run(['git', '-C', str(repository), 'cat-file', 'blob', oid],
                                    capture_output=True, check=True).stdout.decode('utf-8')
            resolved = (copied.parent / target).resolve()
            if destination not in resolved.parents:
                raise ValueError(f'链接越出构建目录: {copied}')
            links.append((copied, resolved))
    pending = list(links)
    while pending:
        unresolved = {path for path, _ in pending}
        ready = [(path, target) for path, target in pending if target not in unresolved]
        if not ready:
            raise ValueError('native 链接形成循环')
        for path, target in ready:
            path.write_bytes(target.read_bytes())
            pending.remove((path, target))
    return len(links)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('astzb/third_party/sockstun/app/src/main/jni'))
    parser.add_argument('--output', type=Path, default=Path('.local-android-tools/prepared-native'))
    args = parser.parse_args()
    print(f'已展开 {prepare(args.source, args.output)} 个 native 链接: {args.output.resolve()}')
