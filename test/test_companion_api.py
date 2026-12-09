import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from pathlib import Path

from flask import Flask

import api_server
import realtime_writer
from companion_api import register_companion_api


def sample(ident=990001, heroes=1):
    return {'battle_id': ident, 'time': 1795755000, 'result': 1, 'attack_name': '互联测试甲',
            'attack_role_id': 'test-a', 'attack_idu': '777001,5', 'defend_idu': '777002,6',
            'attack_union_name': '测试盟', 'defend_name': '互联测试乙', 'npc': 0,
            'attack_all_hero_info': ';'.join(f'{100016 + n},40,1000,900,100' for n in range(heroes)) + ';',
            'defend_all_hero_info': '100023,40,1000,800,200;', 'all_skill_info': '1,200001,10;6,200002,5;'}


class CompanionApiTest(unittest.TestCase):
    def test_real_app_pairing_honors_optional_pc_api_token(self):
        with patch.dict('os.environ', {'STZB_API_TOKEN': 'pc-token'}), patch.object(
            api_server._companion_service, 'open_pairing', return_value={'code': '001234'}
        ):
            client = api_server.app.test_client()
            self.assertEqual(client.post('/api/companion/pairing').status_code, 401)
            self.assertEqual(client.post('/api/companion/pairing', headers={'X-STZB-Token': 'pc-token'}).status_code, 200)
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a, self.b = self.root / 'a.db', self.root / 'b.db'
        for path in (self.a, self.b): api_server.ensure_all_tables(str(path))
        self.selected = {'db_path': str(self.a), 'profile_id': 'server:role'}
        app = Flask(__name__)
        self.service = register_companion_api(app, self.root, lambda: self.selected,
            api_server.ensure_all_tables, realtime_writer.parse_battle_0a, realtime_writer.upsert_battle_0a)
        self.client = app.test_client()
        self.token = self.pair()

    def pair(self):
        response = self.client.post('/api/companion/pairing')
        self.assertEqual(response.status_code, 200)
        response = self.client.post('/api/companion/pair', json={'code': response.json['code'], 'deviceName': '测试手机'})
        self.assertEqual(response.status_code, 200)
        return response.json['token']

    def request(self, path, body=None, token=None):
        headers = {'X-STZB-Sync': self.token if token is None else token}
        return self.client.get(path, headers=headers) if body is None else self.client.post(path, headers=headers, json=body)

    def push(self, report):
        return self.request('/api/companion/battles', {'records': [{'seq': 1, 'payload': report}]})

    def pull(self, after=0, limit=100):
        return self.request(f'/api/companion/battles?after={after}&limit={limit}')

    def test_pair_code_is_local_only_single_use_and_token_is_hashed_on_disk(self):
        denied = self.client.post('/api/companion/pairing', environ_overrides={'REMOTE_ADDR': '192.168.1.2'})
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.client.post('/api/companion/pairing', headers={'Origin': 'https://other-site.example'}).status_code, 403)
        code = self.client.post('/api/companion/pairing').json['code']
        self.assertEqual(self.client.post('/api/companion/pair', json={'code': code}).status_code, 200)
        self.assertEqual(self.client.post('/api/companion/pair', json={'code': code}).status_code, 401)
        self.assertNotIn(self.token, self.service.devices_path.read_text())
        self.assertEqual(self.request('/api/companion/status', token='bad-token').status_code, 401)

    def test_upload_download_preserve_heroes_skills_and_do_not_follow_pc_database_switch(self):
        self.selected = {'db_path': str(self.b), 'profile_id': 'other:role'}
        self.assertEqual(self.push(sample()).status_code, 200)
        response = self.pull()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['database'], 'a.db')
        row = response.json['records'][0]['payload']
        self.assertEqual(row['attack_name'], '互联测试甲')
        self.assertEqual(row['all_skill_info'], sample()['all_skill_info'])
        self.assertEqual(row['attack_idu'].split(',')[0], '777001')
        with closing(sqlite3.connect(self.b)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM battles_v2').fetchone()[0], 0)
        with closing(sqlite3.connect(self.a)) as db:
            self.assertEqual(db.execute('SELECT profile_id FROM attendance').fetchone()[0], 'server:role')

    def test_duplicate_retry_does_not_duplicate_battles_or_attendance(self):
        self.assertEqual(self.push(sample()).status_code, 200)
        cursor = self.pull().json['nextCursor']
        self.assertEqual(self.push(sample()).status_code, 200)
        self.assertEqual(self.pull(cursor).json['records'], [])
        with closing(sqlite3.connect(self.a)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM battles_v2').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM attendance').fetchone()[0], 1)

    def test_old_id_detail_updates_are_incremental_and_export_more_complete_heroes(self):
        self.push(sample(990001))
        self.push(sample(990100))
        cursor = self.pull().json['nextCursor']
        self.push(sample(990001, heroes=3))
        response = self.pull(cursor).json
        self.assertEqual(len(response['records']), 1)
        row = response['records'][0]['payload']
        self.assertEqual(row['battle_id'], 990001)
        self.assertEqual(len([s for s in row['attack_all_hero_info'].split(';') if s]), 3)
        self.assertGreater(response['nextCursor'], cursor)

    def test_pagination_resume_expired_pairing_invalid_upload_and_rate_limit(self):
        self.push(sample(990001)); self.push(sample(990002))
        first = self.pull(limit=1).json
        self.assertTrue(first['hasMore'])
        second = self.pull(after=first['nextCursor'], limit=1).json
        self.assertFalse(second['hasMore'])
        self.assertNotEqual(first['records'][0]['payload']['battle_id'], second['records'][0]['payload']['battle_id'])
        self.assertEqual(self.request('/api/companion/battles?after=-1').status_code, 400)
        self.assertEqual(self.request('/api/companion/battles', {'records': [{'payload': {'battle_id': 0}}]}).status_code, 400)
        code = self.client.post('/api/companion/pairing').json['code']
        self.service.pairings[code]['expires'] = 0
        for _ in range(5): self.assertEqual(self.client.post('/api/companion/pair', json={'code': code}).status_code, 401)
        self.assertEqual(self.client.post('/api/companion/pair', json={'code': code}).status_code, 429)

    def test_mutated_database_is_not_recreated_by_old_pairing(self):
        self.a.unlink()
        response = self.pull()
        self.assertEqual(response.status_code, 409)
        self.assertFalse(self.a.exists())


if __name__ == '__main__':
    unittest.main()
