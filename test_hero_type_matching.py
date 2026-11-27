# -*- coding: utf-8 -*-
"""
测试兵种匹配逻辑
"""
import sqlite3
import sys
sys.path.insert(0, '.')

from intelligence.live_army_service import (
    _parse_army_hero_types,
    _parse_battle_hero_type,
    _match_hero_types
)

# 测试数据
print("=== 测试兵种解析和匹配 ===\n")

# 测试1：实时部队兵种解析
army_hero_type = "2,12;2,32;2,172;"
army_types = _parse_army_hero_types(army_hero_type)
print(f"实时部队兵种: {army_hero_type}")
print(f"解析结果: {army_types}\n")

# 测试2：战报攻方兵种解析
atk_hero_type = "0,23,23,31,"
atk_types = _parse_battle_hero_type(atk_hero_type, "atk")
print(f"战报攻方兵种: {atk_hero_type}")
print(f"解析结果 (atk): {atk_types}\n")

# 测试3：战报守方兵种解析
def_hero_type = "12,21,32,0,"
def_types = _parse_battle_hero_type(def_hero_type, "def")
print(f"战报守方兵种: {def_hero_type}")
print(f"解析结果 (def): {def_types}\n")

# 测试4：匹配度计算
match1 = _match_hero_types(army_types, atk_types)
match2 = _match_hero_types(army_types, def_types)
print(f"实时队伍 vs 战报攻方: 匹配度 {match1}/3")
print(f"实时队伍 vs 战报守方: 匹配度 {match2}/3\n")

# 测试5：查询实际数据
print("=== 查询实际数据 ===\n")
conn = sqlite3.connect('stzb_45.253.243.241.db')
conn.row_factory = sqlite3.Row

# 查找一个有 army_hero_type 的实时部队
army = conn.execute('''
    SELECT army_id, army_hero_type
    FROM world_armies
    WHERE army_hero_type != '' AND army_hero_type IS NOT NULL
    LIMIT 1
''').fetchone()

if army:
    army_dict = dict(army)
    print(f"实时部队 army_id: {army_dict['army_id']}")
    print(f"army_hero_type: {army_dict['army_hero_type']}")
    parsed = _parse_army_hero_types(army_dict['army_hero_type'])
    print(f"解析结果: {parsed}\n")
else:
    print("未找到有 army_hero_type 的实时部队\n")

# 查找一个有 hero_type 的战报
battle = conn.execute('''
    SELECT battle_id, atk_hero_type, def_hero_type
    FROM battles_v2
    WHERE atk_hero_type != '' OR def_hero_type != ''
    LIMIT 1
''').fetchone()

if battle:
    battle_dict = dict(battle)
    print(f"战报 battle_id: {battle_dict['battle_id']}")
    print(f"atk_hero_type: {battle_dict['atk_hero_type']}")
    print(f"def_hero_type: {battle_dict['def_hero_type']}")

    if battle_dict['atk_hero_type']:
        parsed_atk = _parse_battle_hero_type(battle_dict['atk_hero_type'], 'atk')
        print(f"攻方解析: {parsed_atk}")

    if battle_dict['def_hero_type']:
        parsed_def = _parse_battle_hero_type(battle_dict['def_hero_type'], 'def')
        print(f"守方解析: {parsed_def}")
else:
    print("未找到有 hero_type 的战报")

conn.close()
