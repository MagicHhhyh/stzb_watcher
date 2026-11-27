# -*- coding: utf-8 -*-
"""
调试脚本：记录实时部队解析过程
输出原始JSON和解析后的字段
"""
import sqlite3
import json

DB_PATH = 'stzb_45.253.243.241.db'
OUTPUT_FILE = 'debug_army_parsing_output.txt'

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write("=" * 80 + "\n")
    f.write("实时部队数据解析调试信息\n")
    f.write("=" * 80 + "\n\n")

    # 查看 world_armies 表结构
    f.write("=== world_armies 表结构 ===\n")
    schema = conn.execute('PRAGMA table_info(world_armies)').fetchall()
    for col in schema:
        f.write(f"{col['name']:30} {col['type']:10}\n")

    f.write("\n" + "=" * 80 + "\n")
    f.write("=== 实时部队样例数据（前10条） ===\n")
    f.write("=" * 80 + "\n\n")

    # 获取实时部队数据
    rows = conn.execute('''
        SELECT * FROM world_armies
        WHERE army_id IS NOT NULL
        LIMIT 10
    ''').fetchall()

    for idx, row in enumerate(rows, 1):
        f.write(f"\n{'=' * 80}\n")
        f.write(f"部队 #{idx}\n")
        f.write(f"{'=' * 80}\n\n")

        row_dict = dict(row)

        # 基本信息
        f.write("--- 基本信息 ---\n")
        f.write(f"army_id: {row_dict.get('army_id')}\n")
        f.write(f"state: {row_dict.get('state')}\n")
        f.write(f"user_id: {row_dict.get('user_id')}\n")
        f.write(f"target_type: {row_dict.get('target_type')}\n")
        f.write(f"morale: {row_dict.get('morale')}\n")
        f.write(f"real_march_id: {row_dict.get('real_march_id')}\n\n")

        # 位置信息
        f.write("--- 位置信息 ---\n")
        f.write(f"wid_from: {row_dict.get('wid_from')}\n")
        f.write(f"wid_to: {row_dict.get('wid_to')}\n")
        f.write(f"reside_wid: {row_dict.get('reside_wid')}\n")
        f.write(f"stay_wid: {row_dict.get('stay_wid')}\n")
        f.write(f"obstacle_wid: {row_dict.get('obstacle_wid')}\n\n")

        # 时间信息
        f.write("--- 时间信息 ---\n")
        f.write(f"begin_time: {row_dict.get('begin_time')}\n")
        f.write(f"end_time: {row_dict.get('end_time')}\n\n")

        # 兵种/英雄信息
        f.write("--- 兵种/英雄信息 ---\n")
        f.write(f"army_hero_type: {row_dict.get('army_hero_type')}\n")
        f.write(f"buff_ids: {row_dict.get('buff_ids')}\n")
        f.write(f"battle_show: {row_dict.get('battle_show')}\n\n")

        # 原始JSON
        f.write("--- 原始 JSON (raw_json) ---\n")
        if row_dict.get('raw_json'):
            try:
                raw_data = json.loads(row_dict.get('raw_json'))
                f.write(json.dumps(raw_data, ensure_ascii=False, indent=2))
            except:
                f.write(str(row_dict.get('raw_json')))
        else:
            f.write("(无)\n")

        f.write("\n")

    # 查看 world_real_marches 表
    f.write("\n" + "=" * 80 + "\n")
    f.write("=== world_real_marches 表结构 ===\n")
    f.write("=" * 80 + "\n\n")

    march_schema = conn.execute('PRAGMA table_info(world_real_marches)').fetchall()
    for col in march_schema:
        f.write(f"{col['name']:30} {col['type']:10}\n")

    f.write("\n=== world_real_marches 样例数据（前5条） ===\n\n")
    march_rows = conn.execute('''
        SELECT * FROM world_real_marches
        LIMIT 5
    ''').fetchall()

    for march_row in march_rows:
        march_dict = dict(march_row)
        f.write(f"\nreal_march_id: {march_dict.get('real_march_id')}\n")
        f.write(f"march_type: {march_dict.get('march_type')}\n")
        f.write(f"belong_id: {march_dict.get('belong_id')}\n")
        f.write(f"path_id: {march_dict.get('path_id')}\n")
        f.write(f"current_wid: {march_dict.get('current_wid')}\n")
        f.write(f"next_wid: {march_dict.get('next_wid')}\n")
        if march_dict.get('raw_json'):
            f.write("raw_json: ")
            try:
                raw_data = json.loads(march_dict.get('raw_json'))
                f.write(json.dumps(raw_data, ensure_ascii=False))
            except:
                f.write(str(march_dict.get('raw_json')))
        f.write("\n")

    # 查看用户信息表，看是否有关联的玩家名
    f.write("\n" + "=" * 80 + "\n")
    f.write("=== world_map_users 表（关联玩家信息） ===\n")
    f.write("=" * 80 + "\n\n")

    try:
        user_rows = conn.execute('''
            SELECT * FROM world_map_users LIMIT 10
        ''').fetchall()

        for user_row in user_rows:
            user_dict = dict(user_row)
            f.write(f"user_id={user_dict.get('user_id')}, name={user_dict.get('name')}, "
                    f"union_name={user_dict.get('union_name')}, force={user_dict.get('force')}\n")
    except Exception as e:
        f.write(f"读取用户信息出错: {e}\n")

conn.close()

print(f"实时部队解析信息已写入: {OUTPUT_FILE}")
