import os
import json
from contextlib import closing
import sqlite3
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import api_server
import profile_manager
import realtime_writer
import scrapy_v2


class CaptureDatabaseSelectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        for module, attr, value in (
            (profile_manager, 'BASE_DIR', root),
            (profile_manager, 'CURRENT_FILE', os.path.join(root, 'current_profile.json')),
            (profile_manager, 'PROFILES_FILE', os.path.join(root, 'profiles.json')),
            (profile_manager, '_capture_profile', None),
            (profile_manager, '_capture_generation', 0),
            (api_server, 'BASE_DIR', root),
            (api_server, 'PROFILE_FILE', os.path.join(root, 'current_profile.json')),
            (api_server, 'DEFAULT_DB', os.path.join(root, 'default.db')),
            (api_server, '_current_db_path', os.path.join(root, 'default.db')),
            (api_server, '_capture_restore_error', ''),
            (api_server, '_initialized_dbs', set()),
            (realtime_writer, '_writer_generation', -1),
            (realtime_writer, '_writer_db_path', None),
            (realtime_writer, '_writer_cap_dir', root),
            (realtime_writer, 'push_event', lambda *a: None),
            (api_server, 'push_event', lambda *a: None),
            (realtime_writer.RealtimeWriter, '_load_seen_from_db', lambda *a: None),
        ):
            self.enterContext(patch.object(module, attr, value))
        self.client = api_server.app.test_client()
        self.a = os.path.join(root, 'stzb_a.db')
        self.b = os.path.join(root, 'stzb_b.db')
        for path in (self.a, self.b):
            with closing(sqlite3.connect(path)) as conn:
                conn.execute('CREATE TABLE captured(value TEXT)')
                conn.commit()

    def select(self, path, role='codeyu'):
        return self.client.post('/api/profile/manual_save', json={
            'db_path': path, 'role_name': role, 'profile_id': role + ':' + Path(path).stem,
            'cap_dir': 'incorrect/frontend/path',
        })

    def count(self, path):
        with closing(sqlite3.connect(path)) as conn:
            return conn.execute('SELECT COUNT(*) FROM captured').fetchone()[0]

    def record(self, conn, msg_type, data, fpath):
        conn.execute('INSERT INTO captured VALUES (?)', (data,))
        conn.commit()

    def test_loading_profile_without_runtime_start_does_not_enable_capture(self):
        Path(profile_manager.CURRENT_FILE).write_text(
            '{"db_path": "saved.db"}', encoding='utf-8')
        writer = realtime_writer.RealtimeWriter()
        with patch.object(writer, '_dispatch') as dispatch:
            writer.process_data('fixture', 'ignored')
        dispatch.assert_not_called()
        self.assertEqual(self.count(self.a), 0)
        self.assertEqual(self.client.post('/api/refresh').status_code, 409)
        self.assertFalse(self.client.get('/api/profiles').json['capture_enabled'])

    def test_startup_restores_last_choice_for_both_reads_and_writes(self):
        self.select(self.a)
        self.client.post('/api/profile/switch', json={'db_path': self.b})
        saved_id = profile_manager.get_capture_profile()['profile_id']
        profile_manager.set_capture_profile(None)
        api_server._current_db_path = api_server.DEFAULT_DB
        api_server._restore_capture_target()
        body = self.client.get('/api/profiles').json
        self.assertEqual(body['current_id'], saved_id)
        self.assertEqual(body['capture_db'], self.b)
        self.assertTrue(body['capture_enabled'])
        self.assertEqual(api_server._current_db_path, self.b)
        writer = realtime_writer.RealtimeWriter()
        with patch.object(writer, '_dispatch', side_effect=self.record):
            writer.process_data('fixture', 'restored')
        self.assertEqual(self.count(self.a), 0)
        self.assertEqual(self.count(self.b), 1)

    def test_runtime_restores_target_before_starting_writer(self):
        self.select(self.a)
        profile_manager.set_capture_profile(None)

        def start_writer():
            self.assertEqual(profile_manager.get_capture_profile()['db_path'], self.a)
            return None

        with patch.object(api_server, '_runtime_started', False), patch.object(
            api_server, '_watcher_thread', None
        ), patch.object(api_server, '_writer', None), patch.object(
            api_server.threading, 'Thread'
        ), patch.object(api_server, 'start_writer_thread', side_effect=start_writer) as start:
            api_server.start_runtime_services()
            api_server.start_runtime_services()
            start.assert_called_once()

    def test_missing_saved_database_is_not_recreated_or_enabled_on_startup(self):
        missing = os.path.join(self.tmp.name, 'removed.db')
        Path(profile_manager.CURRENT_FILE).write_text(json.dumps({'db_path': missing}), encoding='utf-8')
        with patch.object(api_server, '_runtime_started', False), patch.object(
            api_server, '_watcher_thread', None
        ), patch.object(api_server.threading, 'Thread'):
            api_server.start_runtime_services(start_writer=False)
        self.assertFalse(os.path.exists(missing))
        self.assertIsNone(profile_manager.get_capture_profile())
        body = self.client.get('/api/profiles').json
        self.assertFalse(body['capture_enabled'])
        self.assertIn('重新选择', body['capture_message'])

    def test_invalid_or_absent_profile_keeps_capture_paused(self):
        for content in ('', '{invalid json', '{"db_path": ""}'):
            with self.subTest(content=content):
                Path(profile_manager.CURRENT_FILE).write_text(content, encoding='utf-8')
                self.assertIsNone(api_server._restore_capture_target())
                self.assertIsNone(profile_manager.get_capture_profile())

    def test_frontend_selection_routes_writes_and_switches_without_default_db(self):
        writer = realtime_writer.RealtimeWriter()
        with patch.object(writer, '_dispatch', side_effect=self.record):
            self.assertEqual(self.select(self.a).status_code, 200)
            writer.process_data('fixture', 'first')
            response = self.client.post('/api/profile/switch', json={'db_path': self.b})
            self.assertEqual(response.status_code, 200)
            writer.process_data('fixture', 'second')
        self.assertEqual(self.count(self.a), 1)
        self.assertEqual(self.count(self.b), 1)
        self.assertEqual(api_server._current_db_path, self.b)
        self.assertEqual(profile_manager.load_current_profile()['db_path'], self.b)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, 'stzb.db')))

    def test_manual_bind_normalizes_capture_directory_and_preserves_profiles(self):
        self.assertEqual(self.select(self.a).status_code, 200)
        self.assertEqual(self.select(self.b).status_code, 200)
        target = profile_manager.get_capture_profile()
        self.assertEqual(target['cap_dir'], os.path.join(self.tmp.name, 'capture_new', 'stzb_b'))
        self.assertEqual(len(profile_manager._load_profiles()), 2)
        self.assertEqual(self.client.get('/api/profile').json['capture_db'], self.b)

    def test_pause_blocks_writes_and_reselect_by_profile_resumes(self):
        self.select(self.a)
        pid = profile_manager.get_capture_profile()['profile_id']
        writer = realtime_writer.RealtimeWriter()
        self.client.post('/api/profile/clear')
        with patch.object(writer, '_dispatch', side_effect=self.record):
            writer.process_data('fixture', 'ignored')
            self.assertEqual(self.count(self.a), 0)
            response = self.client.post('/api/switch_profile', json={'profile_id': pid})
            self.assertEqual(response.status_code, 200)
            writer.process_data('fixture', 'resumed')
        self.assertEqual(self.count(self.a), 1)
        self.assertEqual(len(profile_manager._load_profiles()), 1)

    def test_invalid_selection_does_not_change_target(self):
        self.select(self.a)
        response = self.select(os.path.join(self.tmp.name, 'missing.db'))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(profile_manager.get_capture_profile()['db_path'], self.a)
        self.assertEqual(api_server._current_db_path, self.a)

    def test_switch_waits_until_current_packet_finishes(self):
        self.select(self.a)
        writer = realtime_writer.RealtimeWriter()
        entered, release, switching = threading.Event(), threading.Event(), threading.Event()
        results = []

        def record(conn, msg_type, data, fpath):
            entered.set()
            release.wait(5)
            self.record(conn, msg_type, data, fpath)

        def switch():
            switching.set()
            results.append(self.client.post('/api/profile/switch', json={'db_path': self.b}).status_code)

        with patch.object(writer, '_dispatch', side_effect=record):
            producer = threading.Thread(target=writer.process_data, args=('fixture', 'old-target'))
            producer.start()
            self.assertTrue(entered.wait(5))
            consumer = threading.Thread(target=switch)
            consumer.start()
            self.assertTrue(switching.wait(5))
            self.assertEqual(profile_manager._capture_profile['db_path'], self.a)
            release.set()
            producer.join(10)
            consumer.join(10)
            self.assertFalse(producer.is_alive())
            self.assertFalse(consumer.is_alive())
        self.assertEqual(results, [200])
        self.assertEqual(self.count(self.a), 1)
        self.assertEqual(self.count(self.b), 0)

    def test_packet_detection_never_creates_or_overrides_selection(self):
        with patch.object(profile_manager, 'register_profile') as register:
            scrapy_v2._do_bind('1:8001', '2:123', '1', role_id='detected')
            register.assert_not_called()
        self.assertIsNone(profile_manager.get_capture_profile())
        self.select(self.a)
        scrapy_v2._do_bind('3:8001', '2:123', '3', role_id='other')
        self.assertEqual(profile_manager.get_capture_profile()['db_path'], self.a)
        with patch.object(scrapy_v2, 'OUTPUT_BASE', self.tmp.name):
            self.assertEqual(scrapy_v2.ensure_dir('0000000a'),
                             os.path.join(self.tmp.name, 'capture_new', 'stzb_a', '0000000a'))

    def test_runtime_thread_and_sniffer_use_same_writer(self):
        with patch.object(realtime_writer, '_global_writer', None), patch.object(
            realtime_writer.threading, 'Thread'
        ):
            self.assertIs(realtime_writer.start_writer_thread(), realtime_writer.get_writer_instance())

    def test_decoded_packet_waits_for_selection_and_file_scan_does_not_duplicate_it(self):
        writer = realtime_writer.RealtimeWriter()
        body = b'"captured"'
        packet = struct.pack('>III', len(body) + 9, 10, 0) + bytes([2]) + body
        with patch.object(scrapy_v2, 'OUTPUT_BASE', self.tmp.name), patch.object(
            scrapy_v2, '_get_writer', return_value=writer
        ), patch.object(writer, '_dispatch', side_effect=self.record):
            scrapy_v2.process_one_packet(packet, ('1.2.3.4', 8001, 1234))
            self.assertEqual(self.count(self.a), 0)
            self.assertEqual(len(list(Path(self.tmp.name, '_unselected').rglob('*.json'))), 1)
            self.select(self.a)
            scrapy_v2.process_one_packet(packet, ('1.2.3.4', 8001, 1234))
            selected_dir = Path(profile_manager.get_capture_profile()['cap_dir'])
            source = next(selected_dir.rglob('*.json'))
            writer.process_file(str(source), '0000000a')
        self.assertEqual(self.count(self.a), 1)
        self.assertEqual(self.count(self.b), 0)


if __name__ == '__main__':
    unittest.main()
