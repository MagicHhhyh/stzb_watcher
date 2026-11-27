# -*- coding: utf-8 -*-
"""
调试脚本：记录战报解析过程
输出原始JSON和解析后的字段
"""
import sqlite3
import json

DB_PATH = 'stzb_45.253.243.241.db'
OUTPUT_FILE = 'debug_battle_parsing_output.txt'

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write("=" * 80 + "\n")
    f.write("战报数据解析调试信息\n")
    f.write("=" * 80 + "\n\n")

    # 查看 battles_v2 表结构
    f.write("=== battles_v2 表结构 ===\n")
    schema = conn.execute('PRAGMA table_info(battles_v2)').fetchall()
    for col in schema:
        f.write(f"{col['name']:30} {col['type']:10}\n")

    f.write("\n" + "=" * 80 + "\n")
    f.write("=== 战报样例数据（前5条） ===\n")
    f.write("=" * 80 + "\n\n")

    # 获取战报数据
    rows = conn.execute('''
        SELECT * FROM battles_v2
        WHERE battle_id IS NOT NULL
        LIMIT 5
    ''').fetchall()

    for idx, row in enumerate(rows, 1):
        f.write(f"\n{'=' * 80}\n")
        f.write(f"战报 #{idx}\n")
        f.write(f"{'=' * 80}\n\n")

        row_dict = dict(row)

        # 基本信息
        f.write("--- 基本信息 ---\n")
        f.write(f"battle_id: {row_dict.get('battle_id')}\n")
        f.write(f"time: {row_dict.get('time')} ({row_dict.get('time_str')})\n")
        f.write(f"result: {row_dict.get('result')}\n")
        f.write(f"is_npc: {row_dict.get('is_npc')}\n\n")

        # 攻方信息
        f.write("--- 攻方信息 ---\n")
        f.write(f"atk_name: {row_dict.get('atk_name')}\n")
        f.write(f"atk_uid: {row_dict.get('atk_uid')}\n")
        f.write(f"atk_union: {row_dict.get('atk_union')}\n")
        f.write(f"atk_team_id: {row_dict.get('atk_team_id')}\n")
        f.write(f"attack_clan_name: {row_dict.get('attack_clan_name')}\n")
        f.write(f"attack_hp: {row_dict.get('attack_hp')}\n")

        # 攻方英雄
        f.write(f"atk_hero1: id={row_dict.get('atk_hero1_id')}, level={row_dict.get('atk_hero1_level')}, star={row_dict.get('atk_hero1_star')}\n")
        f.write(f"atk_hero2: id={row_dict.get('atk_hero2_id')}, level={row_dict.get('atk_hero2_level')}, star={row_dict.get('atk_hero2_star')}\n")
        f.write(f"atk_hero3: id={row_dict.get('atk_hero3_id')}, level={row_dict.get('atk_hero3_level')}, star={row_dict.get('atk_hero3_star')}\n")

        # 攻方兵种信息（如果有）
        if 'atk_hero_type' in row_dict:
            f.write(f"atk_hero_type: {row_dict.get('atk_hero_type')}\n")
        if 'attack_hero_type' in row_dict:
            f.write(f"attack_hero_type: {row_dict.get('attack_hero_type')}\n")

        f.write("\n--- 守方信息 ---\n")
        f.write(f"def_name: {row_dict.get('def_name')}\n")
        f.write(f"def_uid: {row_dict.get('def_uid')}\n")
        f.write(f"def_union: {row_dict.get('def_union')}\n")
        f.write(f"def_team_id: {row_dict.get('def_team_id')}\n")
        f.write(f"defend_clan_name: {row_dict.get('defend_clan_name')}\n")

        # 守方英雄
        f.write(f"def_hero1: id={row_dict.get('def_hero1_id')}, level={row_dict.get('def_hero1_level')}, star={row_dict.get('def_hero1_star')}\n")
        f.write(f"def_hero2: id={row_dict.get('def_hero2_id')}, level={row_dict.get('def_hero2_level')}, star={row_dict.get('def_hero2_star')}\n")
        f.write(f"def_hero3: id={row_dict.get('def_hero3_id')}, level={row_dict.get('def_hero3_level')}, star={row_dict.get('def_hero3_star')}\n")

        # 守方兵种信息（如果有）
        if 'def_hero_type' in row_dict:
            f.write(f"def_hero_type: {row_dict.get('def_hero_type')}\n")
        if 'defend_hero_type' in row_dict:
            f.write(f"defend_hero_type: {row_dict.get('defend_hero_type')}\n")

        # 技能信息
        f.write(f"\n--- 技能信息 ---\n")
        f.write(f"all_skill_info: {row_dict.get('all_skill_info')}\n")

        # 如果有 raw_report 字段，显示原始JSON
        if 'raw_report' in row_dict and row_dict.get('raw_report'):
            f.write(f"\n--- 原始 JSON (raw_report) ---\n")
            try:
                raw_data = json.loads(row_dict.get('raw_report'))
                f.write(json.dumps(raw_data, ensure_ascii=False, indent=2))
            except:
                f.write(str(row_dict.get('raw_report')))

        f.write("\n")

    # 检查 battle_heroes 表
    f.write("\n" + "=" * 80 + "\n")
    f.write("=== battle_heroes 表数据 ===\n")
    f.write("=" * 80 + "\n\n")

    hero_rows = conn.execute('''
        SELECT * FROM battle_heroes
        LIMIT 20
    ''').fetchall()

    for hero_row in hero_rows:
        hero_dict = dict(hero_row)
        f.write(f"battle_id={hero_dict.get('battle_id')}, side={hero_dict.get('side')}, pos={hero_dict.get('pos')}, "
                f"hero_id={hero_dict.get('hero_id')}, level={hero_dict.get('level')}, star={hero_dict.get('star')}\n")

conn.close()

print(f"战报解析信息已写入: {OUTPUT_FILE}")
