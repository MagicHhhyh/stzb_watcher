# -*- coding: utf-8 -*-
"""
调试模式：记录战报和实时部队的抓包解析过程
在 realtime_writer.py 中添加以下代码来启用调试记录
"""
import json
import os
from datetime import datetime

# 调试开关 - 设置为 False 关闭调试输出
DEBUG_PARSING = False
DEBUG_OUTPUT_DIR = 'debug_parsing_logs'

if DEBUG_PARSING:
    os.makedirs(DEBUG_OUTPUT_DIR, exist_ok=True)

def log_battle_parsing(raw_json, parsed_result, source_file):
    """记录战报解析过程"""
    if not DEBUG_PARSING:
        return

    log_file = os.path.join(DEBUG_OUTPUT_DIR, 'battle_parsing_log.txt')

    with open(log_file, 'a', encoding='utf-8') as f:
        f.write("\n" + "=" * 100 + "\n")
        f.write(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"来源文件: {source_file}\n")
        f.write("=" * 100 + "\n\n")

        f.write("--- 原始 JSON ---\n")
        f.write(json.dumps(raw_json, ensure_ascii=False, indent=2))
        f.write("\n\n")

        f.write("--- 解析结果 ---\n")
        f.write(f"battle_id: {parsed_result.get('battle_id')}\n")
        f.write(f"time: {parsed_result.get('time')} ({parsed_result.get('time_str')})\n")
        f.write(f"result: {parsed_result.get('result')}\n\n")

        f.write("攻方信息:\n")
        f.write(f"  atk_name: {parsed_result.get('atk_name')}\n")
        f.write(f"  atk_uid: {parsed_result.get('atk_uid')}\n")
        f.write(f"  atk_union: {parsed_result.get('atk_union')}\n")
        f.write(f"  atk_team_id: {parsed_result.get('atk_team_id')}\n")
        f.write(f"  atk_hp (兵力): {parsed_result.get('atk_hp')}\n")
        f.write(f"  atk_hero_type (兵种): {parsed_result.get('atk_hero_type')}\n")
        f.write(f"  attack_hero_type_advance: {parsed_result.get('attack_hero_type_advance')}\n")
        f.write(f"  attack_all_hero_info: {parsed_result.get('attack_all_hero_info')}\n")
        f.write(f"  atk_hero1: id={parsed_result.get('atk_hero1_id')}, level={parsed_result.get('atk_hero1_level')}, star={parsed_result.get('atk_hero1_star')}\n")
        f.write(f"  atk_hero2: id={parsed_result.get('atk_hero2_id')}, level={parsed_result.get('atk_hero2_level')}, star={parsed_result.get('atk_hero2_star')}\n")
        f.write(f"  atk_hero3: id={parsed_result.get('atk_hero3_id')}, level={parsed_result.get('atk_hero3_level')}, star={parsed_result.get('atk_hero3_star')}\n\n")

        f.write("守方信息:\n")
        f.write(f"  def_name: {parsed_result.get('def_name')}\n")
        f.write(f"  def_uid: {parsed_result.get('def_uid')}\n")
        f.write(f"  def_union: {parsed_result.get('def_union')}\n")
        f.write(f"  def_team_id: {parsed_result.get('def_team_id')}\n")
        f.write(f"  def_hp (兵力): {parsed_result.get('def_hp')}\n")
        f.write(f"  def_hero_type (兵种): {parsed_result.get('def_hero_type')}\n")
        f.write(f"  defend_hero_type_advance: {parsed_result.get('defend_hero_type_advance')}\n")
        f.write(f"  defend_all_hero_info: {parsed_result.get('defend_all_hero_info')}\n")
        f.write(f"  def_hero1: id={parsed_result.get('def_hero1_id')}, level={parsed_result.get('def_hero1_level')}, star={parsed_result.get('def_hero1_star')}\n")
        f.write(f"  def_hero2: id={parsed_result.get('def_hero2_id')}, level={parsed_result.get('def_hero2_level')}, star={parsed_result.get('def_hero2_star')}\n")
        f.write(f"  def_hero3: id={parsed_result.get('def_hero3_id')}, level={parsed_result.get('def_hero3_level')}, star={parsed_result.get('def_hero3_star')}\n\n")

        f.write(f"all_skill_info: {parsed_result.get('all_skill_info')}\n\n")

def log_army_parsing(raw_json, parsed_result, source_info):
    """记录实时部队解析过程"""
    if not DEBUG_PARSING:
        return

    log_file = os.path.join(DEBUG_OUTPUT_DIR, 'army_parsing_log.txt')

    with open(log_file, 'a', encoding='utf-8') as f:
        f.write("\n" + "=" * 100 + "\n")
        f.write(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"来源: {source_info}\n")
        f.write("=" * 100 + "\n\n")

        f.write("--- 原始 JSON (world_scene army 数据) ---\n")
        f.write(json.dumps(raw_json, ensure_ascii=False, indent=2))
        f.write("\n\n")

        f.write("--- 解析结果 ---\n")
        f.write(f"army_id: {parsed_result.get('army_id')}\n")
        f.write(f"state: {parsed_result.get('state')}\n")
        f.write(f"user_id: {parsed_result.get('user_id')}\n")
        f.write(f"target_type: {parsed_result.get('target_type')}\n")
        f.write(f"wid_from: {parsed_result.get('wid_from')}\n")
        f.write(f"wid_to: {parsed_result.get('wid_to')}\n")
        f.write(f"begin_time: {parsed_result.get('begin_time')}\n")
        f.write(f"end_time: {parsed_result.get('end_time')}\n")
        f.write(f"morale: {parsed_result.get('morale')}\n")
        f.write(f"army_hero_type (兵种): {parsed_result.get('army_hero_type')}\n")
        f.write(f"buff_ids: {parsed_result.get('buff_ids')}\n")
        f.write(f"battle_show: {parsed_result.get('battle_show')}\n")
        f.write(f"real_march_id: {parsed_result.get('real_march_id')}\n\n")

print("调试记录模块已加载")
print(f"调试日志将保存到: {os.path.abspath(DEBUG_OUTPUT_DIR)}")
