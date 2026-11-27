import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import api_server
import db_build
import db_import
import db_import_ext
import game_catalog
import realtime_writer
import sim_data
from scripts.sync_game_catalog import synchronize


ROOT = Path(__file__).resolve().parents[1]


class GameCatalogTest(unittest.TestCase):
    def test_importers_and_simulator_share_canonical_names(self):
        for hero_id in ('100016', '100649', '130016'):
            expected = game_catalog.hero_names()[hero_id]
            for module in (db_build, db_import, realtime_writer):
                self.assertEqual(module.HERO_NAMES[hero_id], expected)
            self.assertEqual(db_import_ext.HERO_NAMES[int(hero_id)], expected)
        self.assertEqual(db_build.SKILL_NAMES, game_catalog.skill_names())
        self.assertEqual(db_import.SKILL_NAMES, game_catalog.skill_names())
        for hero in sim_data.load_heroes():
            self.assertEqual(hero['name'], game_catalog.hero_names()[str(hero['id'])])
        for skill in sim_data.load_skills():
            self.assertEqual(skill['name'], game_catalog.skill_names()[str(skill['id'])])

    def test_browser_projection_preserves_season_icons_stars_and_history(self):
        catalog = game_catalog.browser_catalog()
        self.assertEqual(catalog['heroes']['130016']['iconId'], 100016)
        self.assertEqual(catalog['heroes']['100016']['quality'], 5)
        self.assertEqual(catalog['heroes']['100352']['quality'], 4)
        self.assertEqual(catalog['heroes']['100016']['country'], '蜀')
        self.assertEqual(catalog['heroes']['100016']['type'], '步')
        self.assertIn('100674', catalog['heroes'])  # 未发布武将仍可展示历史战报。
        self.assertNotIn(100674, {hero['id'] for hero in sim_data.load_heroes()})
        self.assertEqual(catalog['skills']['200001']['name'], '衣带密诏')
        self.assertEqual(catalog['skills']['200001']['type'], '主动')

    def test_browser_resource_requires_no_database_or_archive_data(self):
        with patch.object(api_server, 'get_db', side_effect=AssertionError('资料查询不能访问业务库')):
            response = api_server.app.test_client().get('/api/catalog.js')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'application/javascript')
        self.assertIn('getHero', response.get_data(as_text=True))
        html = api_server.app.test_client().get('/').get_data(as_text=True)
        self.assertLess(html.index('/api/catalog.js'), html.index('/static/app1.js'))
        self.assertNotIn('/static/hero_data.js', html)
        self.assertNotIn('/static/herocfg.js', html)

    @unittest.skipUnless(shutil.which('node'), '需要 Node 验证浏览器兼容接口')
    def test_generated_script_executes_with_legacy_browser_helpers(self):
        program = game_catalog.browser_script() + "\nconsole.log(JSON.stringify([getHero(130016),getSkill(200001),getSkill(999999999),getHero(999999999)]));"
        result = subprocess.run(['node'], input=program, text=True, encoding='utf-8',
                                capture_output=True, timeout=10, check=True)
        hero, skill, unknown_skill, unknown_hero = json.loads(result.stdout)
        self.assertEqual(hero['name'], '刘备')
        self.assertEqual(hero['iconId'], 100016)
        self.assertEqual(skill, '衣带密诏')
        self.assertEqual(unknown_skill, '技能999999999')
        self.assertEqual(unknown_hero['name'], '武将999999999')

    def test_rejects_unknown_configuration_table(self):
        with self.assertRaises(ValueError):
            game_catalog.load_table('../profiles.json')


class GameCatalogSyncTest(unittest.TestCase):
    def test_sync_repairs_copies_and_snapshot_checksums_without_changing_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'battle-engine/src/main/resources/battle-config'
            source.mkdir(parents=True)
            names = (*game_catalog.TABLES, 'hero_extra.json', 'skill_extra.json')
            for name in names:
                shutil.copyfile(game_catalog.CONFIG_DIR / name, source / name)
            before = {name: (source / name).read_bytes() for name in names}
            self.assertTrue(synchronize(root, write=True))
            self.assertEqual(synchronize(root), [])
            snapshot = root / 'data/intelligence/client-9.2.2'
            manifest = json.loads((snapshot / 'manifest.json').read_text(encoding='utf-8'))
            for name in ('manifest.json', 'land_intelligence_rules.json', 'world_scene_schema.json'):
                self.assertNotIn(b'\r\n', (snapshot / name).read_bytes())
            manifest['files'][0]['sha256'] = 'invalid'
            (snapshot / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            android_copy = root / 'astzb/battle-engine-android/src/main/resources/battle-config/hero_table.csv'
            android_copy.write_text('stale', encoding='utf-8')
            drift = synchronize(root)
            self.assertIn(android_copy, drift)
            self.assertIn(snapshot / 'manifest.json', drift)
            synchronize(root, write=True)
            self.assertEqual(synchronize(root), [])
            self.assertEqual({name: (source / name).read_bytes() for name in names}, before)
            assets = root / 'astzb/app/src/main/assets'
            self.assertEqual(json.loads((assets / 'herocfg.json').read_text(encoding='utf-8'))['100016']['quality'], 5)


if __name__ == '__main__':
    unittest.main()
