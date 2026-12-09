import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_android_native import prepare


class PrepareAndroidNativeTest(unittest.TestCase):
    def test_materializes_git_header_links_without_modifying_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / 'jni', root / 'prepared'
            repo = source / 'dependency'
            (repo / 'include').mkdir(parents=True)
            (repo / 'src').mkdir()
            (source / 'Android.mk').write_text('# fixture\n')
            (repo / 'src/header.h').write_bytes(b'typedef int Fixture;\n')
            (repo / 'include/header.h').write_bytes(b'../src/header.h')
            subprocess.run(['git', 'init', str(repo)], capture_output=True, check=True)
            oid = subprocess.run(['git', '-C', str(repo), 'hash-object', '-w', '--stdin'],
                                 input=b'../src/header.h', capture_output=True, check=True).stdout.decode().strip()
            subprocess.run(['git', '-C', str(repo), 'update-index', '--add', '--cacheinfo',
                            f'120000,{oid},include/header.h'], capture_output=True, check=True)
            self.assertEqual(prepare(source, target), 1)
            self.assertEqual((target / 'dependency/include/header.h').read_bytes(), b'typedef int Fixture;\n')
            self.assertEqual((repo / 'include/header.h').read_bytes(), b'../src/header.h')
            self.assertFalse((target / 'dependency/.git').exists())

    def test_source_cannot_be_used_as_build_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError): prepare(root, root)
            with self.assertRaises(ValueError): prepare(root, root / 'nested')


if __name__ == '__main__':
    unittest.main()
