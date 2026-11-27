import json
import re
import sqlite3
import unittest
from dataclasses import replace
from unittest.mock import patch

import realtime_writer
from intelligence.live_army_service import LiveArmyService
from test.test_world_scene_parser import world_city, world_payload
from world_scene.parser import WorldSceneAssembler, parse_world_scene_packet


NOW_MS = 1_795_755_110_000


def captured_army():
    # 2026-11-27 PC 5028 抓包的 33 字段部队形状；用户、部队 ID 匿名化。
    return [
        4, 42, 7420753, 11630930, 1795755106, 1795757230,
        0, 0, 0, 0, 11630930, 0, 0, 0, 0, '0,0;0,0;0,0;',
        '2,12;2,12;2,21;', '', '', None, None, 0, 0, 1795752507,
        1794117485, 0, 0, 120, 0, '', 0, '', 545861,
    ]


def extended_payload(**kwargs):
    return world_payload(**kwargs) + [{}, [], {}]


def wire_text(payload):
    # 与实际 plain_str 包一样，数字对象键不带引号，空值使用 JSON null。
    return re.sub(r'"(\d+)":', r'\1:', json.dumps(payload, ensure_ascii=False))


class ExtendedWorldSceneTest(unittest.TestCase):
    def parse(self, cmd, payload):
        with patch('world_scene.parser.DEBUG_PARSING_ENABLED', False):
            return parse_world_scene_packet(cmd, wire_text(payload), '34-slot-fixture', NOW_MS)

    def test_common_fields_have_same_meaning_as_legacy_payload(self):
        common = world_payload(
            marker=545861,
            armies={'1001': captured_army()},
            chunks={'7420753': {'0': world_city('测试格子')}},
            real_march={'9001': [10001, 10002, 1795755100, 10004, 1795755110,
                                 20, 5, 1, 2, 3, 42, 100, 0, 0]},
            block_armies={'7': [1001]},
        )
        common[17] = [740, 750, 750, 760]
        common[20] = [7, 1]
        legacy = self.parse(5026, common)
        for cmd in (5026, 5028):
            with self.subTest(cmd=cmd):
                extended = self.parse(cmd, common + [{}, [], {}])
                self.assertEqual(replace(extended, cmd_id=legacy.cmd_id,
                                         payload_len=legacy.payload_len,
                                         raw_payload=legacy.raw_payload), legacy)
                self.assertEqual(extended.payload_len, 34)
                army = extended.armies[1001]
                self.assertEqual((army.user_id, army.state, army.morale), (42, 4, 120))
                self.assertEqual(army.army_hero_type, '2,12;2,12;2,21;')
                self.assertEqual(army.state_id, 545861)

    def test_unknown_extension_contents_remain_in_raw_payload(self):
        payload = extended_payload(marker=91)
        payload[31:] = [{'future': [1, 2]}, ['future'], {'future': 3}]
        packet = self.parse(5028, payload)
        self.assertEqual(packet.raw_payload, wire_text(payload))
        self.assertEqual(packet.payload_len, 34)

    def test_invalid_lengths_and_shifted_core_fields_are_rejected(self):
        for length in (0, 30, 32, 33, 35):
            with self.subTest(length=length), self.assertRaises(ValueError):
                self.parse(5026, [{}] * length)
        for slot, wrong in ((6, []), (14, []), (29, []), (7, {}), (18, {})):
            payload = extended_payload()
            payload[slot] = wrong
            with self.subTest(slot=slot), self.assertRaises(ValueError):
                self.parse(5028, payload)

    def test_writer_assembly_storage_and_live_army_projection(self):
        conn = sqlite3.connect(':memory:')
        self.addCleanup(conn.close)
        assembler = WorldSceneAssembler()

        def persist(cmd, payload, now):
            with patch('world_scene.parser.DEBUG_PARSING_ENABLED', False), patch(
                'realtime_writer.time.time', return_value=now / 1000
            ):
                return realtime_writer.persist_world_scene_packet(
                    conn, cmd, wire_text(payload), '34-slot-fixture', assembler)

        first = extended_payload(marker=0, armies={'1001': captured_army()})
        self.assertIsNone(persist('000013a2', first, NOW_MS))
        complete = extended_payload(marker=545861)
        event = persist('000013a2', complete, NOW_MS)
        self.assertTrue(event['snapshot_complete'])
        snapshot = LiveArmyService(conn, now_ms=NOW_MS).snapshot()
        self.assertEqual(snapshot['summary']['current'], 1)
        self.assertEqual(snapshot['current'][0]['ownerName'], '主公')
        self.assertEqual(snapshot['current'][0]['stateKey'], 'returning')

        updated = captured_army()
        updated[0], updated[3] = 5, 7420753
        persist('000013a4', extended_payload(marker=545862, armies={'1001': updated}), NOW_MS + 1000)
        snapshot = LiveArmyService(conn, now_ms=NOW_MS + 1000).snapshot()
        self.assertEqual(snapshot['current'][0]['stateKey'], 'reside')
        stale = persist('000013a4', extended_payload(marker=545860, armies={'1001': [0]}), NOW_MS + 1500)
        self.assertIsNone(stale)
        persist('000013a4', extended_payload(marker=545863, armies={'1001': [0]}), NOW_MS + 2000)
        snapshot = LiveArmyService(conn, now_ms=NOW_MS + 2000).snapshot()
        self.assertEqual(snapshot['summary']['current'], 0)
        self.assertEqual(snapshot['summary']['recentOffline'], 1)
        rows = conn.execute('SELECT payload_len, raw_payload FROM world_scene_packets').fetchall()
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row[0] == 34 for row in rows))
        self.assertTrue(all(
            len(json.loads(re.sub(r'(?<=[{,])\s*(\d+)\s*(?=:)', r'"\1"', raw))) == 34
            for row in rows for raw in row[1].splitlines()
        ))


if __name__ == '__main__':
    unittest.main()
