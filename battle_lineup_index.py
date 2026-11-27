# -*- coding: utf-8 -*-
"""
battle_lineup_index.py
战斗阵容索引模块，维护完整阵容的战报索引
"""
import sqlite3
import time


def ensure_schema(conn):
    """创建阵容索引表"""
    # 完整阵容战报表 - 记录所有3英雄齐全的战报
    conn.execute('''
        CREATE TABLE IF NOT EXISTS complete_battle_lineups (
            battle_id INTEGER NOT NULL,
            side TEXT NOT NULL,
            player_name TEXT NOT NULL DEFAULT '',
            player_uid TEXT NOT NULL DEFAULT '',
            player_union TEXT NOT NULL DEFAULT '',
            clan_name TEXT NOT NULL DEFAULT '',
            team_id INTEGER NOT NULL DEFAULT 0,
            result INTEGER NOT NULL DEFAULT 0,
            is_npc INTEGER NOT NULL DEFAULT 0,
            battle_time INTEGER NOT NULL DEFAULT 0,
            battle_time_text TEXT NOT NULL DEFAULT '',
            hero1_id INTEGER NOT NULL DEFAULT 0,
            hero2_id INTEGER NOT NULL DEFAULT 0,
            hero3_id INTEGER NOT NULL DEFAULT 0,
            hero1_level INTEGER NOT NULL DEFAULT 0,
            hero2_level INTEGER NOT NULL DEFAULT 0,
            hero3_level INTEGER NOT NULL DEFAULT 0,
            hero1_star INTEGER NOT NULL DEFAULT 0,
            hero2_star INTEGER NOT NULL DEFAULT 0,
            hero3_star INTEGER NOT NULL DEFAULT 0,
            all_skill_info TEXT NOT NULL DEFAULT '',
            max_troops INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (battle_id, side)
        )
    ''')

    # 最新完整阵容表 - 记录每个 team_id+side 的最新完整阵容
    conn.execute('''
        CREATE TABLE IF NOT EXISTS latest_complete_lineups (
            team_id INTEGER NOT NULL,
            side TEXT NOT NULL,
            player_name TEXT NOT NULL DEFAULT '',
            player_uid TEXT NOT NULL DEFAULT '',
            player_union TEXT NOT NULL DEFAULT '',
            battle_id INTEGER NOT NULL,
            battle_time INTEGER NOT NULL DEFAULT 0,
            battle_time_text TEXT NOT NULL DEFAULT '',
            hero1_id INTEGER NOT NULL DEFAULT 0,
            hero2_id INTEGER NOT NULL DEFAULT 0,
            hero3_id INTEGER NOT NULL DEFAULT 0,
            hero1_level INTEGER NOT NULL DEFAULT 0,
            hero2_level INTEGER NOT NULL DEFAULT 0,
            hero3_level INTEGER NOT NULL DEFAULT 0,
            hero1_star INTEGER NOT NULL DEFAULT 0,
            hero2_star INTEGER NOT NULL DEFAULT 0,
            hero3_star INTEGER NOT NULL DEFAULT 0,
            all_skill_info TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (team_id, side)
        )
    ''')

    # 创建索引加速查询
    conn.execute('CREATE INDEX IF NOT EXISTS idx_complete_lineups_time ON complete_battle_lineups(battle_time DESC)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_complete_lineups_player ON complete_battle_lineups(player_uid, team_id)')
    conn.execute('CREATE INDEX IF NOT EXISTS idx_latest_lineups_player ON latest_complete_lineups(player_uid)')

    conn.commit()


def upsert_battle(conn, battle):
    """
    插入或更新完整阵容的战报
    只处理3个英雄都存在的阵容
    """
    battle_id = battle.get('battle_id')
    if not battle_id:
        return

    # 处理攻守双方
    for side in ['atk', 'def']:
        _upsert_side_lineup(conn, battle, side)

    conn.commit()


def _upsert_side_lineup(conn, battle, side):
    """处理单方阵容数据"""
    battle_id = battle.get('battle_id')

    # 获取该方的英雄数据
    heroes = battle.get(f'{side}_heroes', [])

    # 检查是否有3个英雄且都有效
    if len(heroes) < 3:
        return

    hero1 = heroes[0] if len(heroes) > 0 else {}
    hero2 = heroes[1] if len(heroes) > 1 else {}
    hero3 = heroes[2] if len(heroes) > 2 else {}

    hero1_id = hero1.get('hero_id', 0)
    hero2_id = hero2.get('hero_id', 0)
    hero3_id = hero3.get('hero_id', 0)

    # 必须3个英雄ID都大于0
    if not (hero1_id > 0 and hero2_id > 0 and hero3_id > 0):
        return

    # 获取玩家信息
    player_name = battle.get(f'{side}_name', '')
    player_uid = battle.get(f'{side}_uid', '')
    player_union = battle.get(f'{side}_union', '')
    clan_name = battle.get(f'{"attack" if side == "atk" else "defend"}_clan_name', '')
    team_id = battle.get(f'{side}_team_id', 0)

    battle_time = battle.get('time', 0)
    battle_time_text = battle.get('time_str', '')
    result = battle.get('result', 0)
    is_npc = battle.get('is_npc', 0) or battle.get('isnpc', 0)
    all_skill_info = battle.get('all_skill_info', '')
    attack_hp = battle.get('attack_hp', 0)

    # 插入到 complete_battle_lineups
    conn.execute('''
        INSERT OR REPLACE INTO complete_battle_lineups (
            battle_id, side, player_name, player_uid, player_union, clan_name,
            team_id, result, is_npc, battle_time, battle_time_text,
            hero1_id, hero2_id, hero3_id,
            hero1_level, hero2_level, hero3_level,
            hero1_star, hero2_star, hero3_star,
            all_skill_info, max_troops
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        battle_id, side, player_name, player_uid, player_union, clan_name,
        team_id, result, is_npc, battle_time, battle_time_text,
        hero1_id, hero2_id, hero3_id,
        hero1.get('level', 0), hero2.get('level', 0), hero3.get('level', 0),
        hero1.get('star', 0), hero2.get('star', 0), hero3.get('star', 0),
        all_skill_info, attack_hp
    ))

    # 如果有 team_id，更新 latest_complete_lineups
    if team_id > 0:
        # 检查是否需要更新（比现有记录更新）
        existing = conn.execute(
            'SELECT battle_time FROM latest_complete_lineups WHERE team_id=? AND side=?',
            (team_id, side)
        ).fetchone()

        if not existing or battle_time > existing[0]:
            conn.execute('''
                INSERT OR REPLACE INTO latest_complete_lineups (
                    team_id, side, player_name, player_uid, player_union,
                    battle_id, battle_time, battle_time_text,
                    hero1_id, hero2_id, hero3_id,
                    hero1_level, hero2_level, hero3_level,
                    hero1_star, hero2_star, hero3_star,
                    all_skill_info, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                team_id, side, player_name, player_uid, player_union,
                battle_id, battle_time, battle_time_text,
                hero1_id, hero2_id, hero3_id,
                hero1.get('level', 0), hero2.get('level', 0), hero3.get('level', 0),
                hero1.get('star', 0), hero2.get('star', 0), hero3.get('star', 0),
                all_skill_info, int(time.time())
            ))
