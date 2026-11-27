import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import api_server
import game_catalog
import sim_data
from official_catalog import ImportFailure, OfficialCatalogImporter, RestrictedRedirect, image_extension, image_url, parse_page, source_url
from scripts.sync_game_catalog import synchronize


HERO_URL = 'https://stzb.163.com/herolist/100841.html'
SKILL_URL = 'https://stzb.163.com/jinenglist/200301.html'
HERO_HTML = '''<html><h1>导航，不是正文</h1><div class="role-content"><h1>刘秀-汉-骑</h1>
<p class="desc">测试人物介绍</p><p class="attr-list"><span>cost：3.5</span><span>兵种：骑</span><span>攻击距离：3</span></p>
<p><span>初始攻击：89.0</span><span>初始防御：80.0</span><span>初始谋略：95.0</span><span>初始速度：92.0</span><span>初始攻城：6.0</span></p>
<dl class="group"><dt>基础战法：</dt><dd>光武中兴：测试说明</dd></dl>
<span class="role-img"><img src="https://g0.gph.netease.com/ngsocial/community/stzb/cn/cards/cut/card_medium_100841.jpg?gameid=g10"><i class="role-img-mask role-img-mask-05"></i></span>
</div><span id="role_id">100841</span></html>'''
SKILL_HTML = '''<div class="role-content"><h1>未雨绸缪</h1><p class="desc">测试战法描述 &amp; 效果。</p>
<dl><dd><span>战法品质：A</span><span>战法类型：主动</span><span>兵种类型：<img alt="骑" src="ignored"></span>
<span>有效距离：1</span><span>目标群体：自己</span><span>发动几率：45%</span></dd></dl>
<img class="role-img" src="https://g0.gph.netease.com/ngsocial/community/stzb/front_end/img/jineng/tactics_002.png?gameid=g10"></div>'''
JPEG = b'\xff\xd8\xff\xe0fixture\xff\xd9'


class OfficialParserTest(unittest.TestCase):
    def test_real_page_structure_maps_explicit_hero_fields_and_units(self):
        value = parse_page(HERO_URL, HERO_HTML)
        self.assertEqual(value['id'], 100841)
        self.assertEqual(value['name'], '刘秀')
        self.assertEqual(value['fields']['cost'], '35')
        self.assertEqual(value['fields']['attack_base'], '8900')
        self.assertEqual(value['fields']['intel_base'], '9500')
        self.assertEqual(value['fields']['quality'], '4')
        self.assertEqual(value['fields']['hero_type'], '3')
        self.assertNotIn('attack_grow', value['fields'])
        self.assertNotIn('skill_init', value['fields'])
        without_grade = HERO_HTML.replace('role-img-mask-05', 'other-mask')
        value = parse_page(HERO_URL, '<nav><i class="star-4"></i></nav>' + without_grade)
        self.assertNotIn('quality', value['fields'])

    def test_skill_description_type_probability_and_icon(self):
        value = parse_page(SKILL_URL, SKILL_HTML)
        self.assertEqual(value['name'], '未雨绸缪')
        self.assertEqual(value['fields']['skill_type'], '3')
        self.assertEqual(value['fields']['probability_max'], '45')
        self.assertEqual(value['fields']['target_description'], '自己')
        self.assertEqual(value['details']['兵种类型'], ['骑'])
        self.assertIn('&', value['fields']['description'])
        self.assertNotIn('main_detail', value['fields'])

    def test_arbitrary_hosts_and_nonofficial_images_are_rejected(self):
        for url in ('http://stzb.163.com/herolist/100841.html', 'https://stzb.163.com.evil.test/herolist/100841.html',
                    'https://127.0.0.1/herolist/100841.html', 'https://user@stzb.163.com/herolist/100841.html',
                    HERO_URL + '?redirect=1', 'https://stzb.163.com:444/herolist/100841.html'):
            with self.subTest(url=url), self.assertRaises(ImportFailure): source_url(url)
        for url in ('http://g0.gph.netease.com/p.jpg', 'https://evil.test/p.jpg', 'https://g0.gph.netease.com:444/p.jpg'):
            with self.subTest(url=url), self.assertRaises(ImportFailure): image_url(url)
        redirect = RestrictedRedirect(image_url)
        with self.assertRaises(ImportFailure):
            redirect.redirect_request(None, None, 302, 'redirect', {}, 'http://127.0.0.1/a.jpg')

    def test_wrong_id_error_page_and_malformed_fields_are_not_importable(self):
        for html in ('<h1>404 Not Found</h1>', HERO_HTML.replace('>100841<', '>100842<'), HERO_HTML.replace('cost：3.5', 'cost：invalid')):
            with self.assertRaises(ImportFailure): parse_page(HERO_URL, html)
        with self.assertRaises(ImportFailure):
            parse_page(SKILL_URL, SKILL_HTML.replace('45%', '145%'))
        with self.assertRaises(ImportFailure): image_extension(b'<html>not an image</html>')


class OfficialImportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / 'battle-engine/src/main/resources/battle-config'
        self.config.mkdir(parents=True)
        for name in (*game_catalog.TABLES, 'hero_extra.json', 'skill_extra.json'):
            shutil.copyfile(game_catalog.CONFIG_DIR / name, self.config / name)
        # 不依赖开发仓库是否已经导入这两个示例。
        for kind, ident in (('heroes', '100841'), ('skills', '200301')):
            path = self.config / ('hero_table.csv' if kind == 'heroes' else 'skill_table.csv')
            with path.open(encoding='utf-8-sig', newline='') as f:
                reader = csv.DictReader(f); columns = reader.fieldnames; rows = list(reader)
            key = 'heroid' if kind == 'heroes' else 'skill_id'
            with path.open('w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=columns); writer.writeheader()
                writer.writerows(row for row in rows if row[key] != ident)
        synchronize(self.root, write=True)
        self.refreshes = []
        self.service = OfficialCatalogImporter(self.root, fetch=self.fetch, refresh=lambda: self.refreshes.append(True))

    def fetch(self, url, is_image=False):
        if is_image: return JPEG
        return (HERO_HTML if url == HERO_URL else SKILL_HTML).encode('utf-8')

    def row(self, kind, ident):
        _, _, rows = self.service._rows(kind)
        key = 'heroid' if kind == 'heroes' else 'skill_id'
        return next(row for row in rows if row[key] == str(ident))

    def test_preview_does_not_write_and_commit_saves_image_and_syncs(self):
        source = self.config / 'hero_table.csv'
        source.write_bytes(b'\xef\xbb\xbf' + source.read_bytes())
        before = (self.config / 'hero_table.csv').read_bytes()
        value = self.service.preview(HERO_URL)
        self.assertFalse(value['exists'])
        self.assertEqual((self.config / 'hero_table.csv').read_bytes(), before)
        self.assertFalse((self.config / 'official_imports.json').exists())
        result = self.service.import_url(HERO_URL, value['sourceSha256'])
        self.assertTrue(result['displayOnly'])
        self.assertEqual(self.row('heroes', 100841)['is_release'], '0')
        self.assertEqual(self.row('heroes', 100841)['attack_grow'], '')
        self.assertTrue(source.read_bytes().startswith(b'\xef\xbb\xbf'))
        self.assertEqual((self.root / result['imageLocalUrl'].lstrip('/')).read_bytes(), JPEG)
        self.assertEqual(synchronize(self.root), [])
        self.assertEqual(self.refreshes, [True])

    def test_skill_import_and_hot_lookup_avoid_simulation_with_missing_rules(self):
        self.service.import_url(HERO_URL)
        self.service.import_url(SKILL_URL)
        with patch.object(game_catalog, 'CONFIG_DIR', self.config):
            for fn in (game_catalog.load_table, game_catalog.hero_names, game_catalog.skill_names, game_catalog.official_metadata,
                       game_catalog.browser_catalog, sim_data.load_heroes, sim_data.load_skills): fn.cache_clear()
            try:
                self.assertEqual(game_catalog.hero_names()['100841'], '刘秀')
                self.assertEqual(game_catalog.skill_names()['200301'], '未雨绸缪')
                self.assertEqual(sim_data.hero_index()[100841]['name'], '刘秀')
                self.assertTrue(sim_data.hero_index()[100841]['portraitLocal'])
                self.assertEqual(sim_data.skill_index()[200301]['name'], '未雨绸缪')
                self.assertNotIn(100841, {row['id'] for row in sim_data.load_heroes()})
                self.assertNotIn(200301, {row['id'] for row in sim_data.load_skills()})
                self.assertTrue(game_catalog.browser_catalog()['heroes']['100841']['avatar'].startswith('/static/'))
            finally:
                for fn in (game_catalog.load_table, game_catalog.hero_names, game_catalog.skill_names, game_catalog.official_metadata,
                           game_catalog.browser_catalog, sim_data.load_heroes, sim_data.load_skills): fn.cache_clear()

    def test_existing_values_survive_overwrite_and_duplicate_is_rejected(self):
        self.service.import_url(HERO_URL)
        path, columns, rows = self.service._rows('heroes')
        for row in rows:
            if row['heroid'] == '100841': row.update(attack_grow='325', skill_init='200001')
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=columns); writer.writeheader(); writer.writerows(rows)
        with self.assertRaises(ImportFailure) as error: self.service.import_url(HERO_URL)
        self.assertEqual(error.exception.status, 409)
        preview = self.service.preview(HERO_URL)
        self.service.import_url(HERO_URL, preview['sourceSha256'], overwrite=True)
        self.assertEqual(self.row('heroes', 100841)['attack_grow'], '325')
        self.assertEqual(self.row('heroes', 100841)['skill_init'], '200001')

    def test_changed_page_and_failed_sync_leave_source_unmodified(self):
        before = (self.config / 'hero_table.csv').read_bytes()
        with self.assertRaises(ImportFailure) as error: self.service.import_url(HERO_URL, '0' * 64)
        self.assertEqual(error.exception.status, 409)
        with patch('official_catalog.synchronize', side_effect=RuntimeError('sync failed')):
            with self.assertRaises(RuntimeError): self.service.import_url(HERO_URL)
        self.assertEqual((self.config / 'hero_table.csv').read_bytes(), before)
        self.assertFalse((self.config / 'official_imports.json').exists())
        self.assertEqual(list((self.root / 'static/catalog-images').rglob('*.jpg')), [])
        self.assertEqual(synchronize(self.root), [])

    def test_api_contract_and_optional_token(self):
        client = api_server.app.test_client()
        with patch('official_catalog.OfficialCatalogImporter', return_value=self.service), patch.object(api_server, 'push_event'):
            preview = client.post('/api/catalog/import/preview', json={'url': SKILL_URL})
            self.assertEqual(preview.status_code, 200)
            with patch.dict('os.environ', {'STZB_API_TOKEN': 'test-token'}):
                self.assertEqual(client.post('/api/catalog/import', json={'url': SKILL_URL}).status_code, 401)
                saved = client.post('/api/catalog/import', json={'url': SKILL_URL, 'sourceSha256': preview.json['sourceSha256']},
                                    headers={'X-STZB-Token': 'test-token'})
            self.assertEqual(saved.status_code, 200)
            self.assertEqual(client.post('/api/catalog/import', json={'url': SKILL_URL}).status_code, 409)
            self.assertEqual(client.post('/api/catalog/import', json={'url': SKILL_URL, 'overwrite': True}).status_code, 400)
            self.assertEqual(client.post('/api/catalog/import', json={'url': SKILL_URL, 'overwrite': 'false'}).status_code, 400)
            self.assertEqual(client.post('/api/catalog/import', json=[]).status_code, 400)
        page = client.get('/catalog-import')
        self.assertEqual(page.status_code, 200)
        page.close()


if __name__ == '__main__':
    unittest.main()
