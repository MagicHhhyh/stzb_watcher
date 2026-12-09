import json
import unittest
from pathlib import Path

import realtime_writer


class BattleReportParityTest(unittest.TestCase):
    def test_shared_contract_matches_pc_authority(self):
        path = Path(__file__).resolve().parents[1] / 'protocol/contracts/battle-report-pc-parity.json'
        contract = json.loads(path.read_text(encoding='utf-8'))
        for case in contract['cases']:
            with self.subTest(case=case['name']):
                parser = realtime_writer.parse_battle_0a if case['command'] == 10 else realtime_writer.parse_battle_5c
                rows = parser(case['payload'], 'contract')
                self.assertEqual(len(rows), 1)
                row = rows[0]
                for target, source in contract['mapping'].items():
                    self.assertEqual(row.get(source, ''), case['expected'][target], target)
                for side, target in (('atk', 'attackerHeroes'), ('def', 'defenderHeroes')):
                    heroes = [{'heroId': h['hero_id'], 'level': h['level'], 'star': h['star'],
                               'maxHp': h['max_hp'], 'remainHp': h['remain_hp'], 'damageTaken': h['damage_taken'], 'pos': i}
                              for i, h in enumerate(row[side + '_heroes'])]
                    self.assertEqual(heroes, case['expected'][target])


if __name__ == '__main__':
    unittest.main()
