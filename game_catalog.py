"""PC 武将/战法资料入口。配置只维护 battle-engine 的 battle-config 源表。"""
import csv
import json
import sys
from functools import lru_cache
from pathlib import Path


RESOURCE_ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
CONFIG_DIR = RESOURCE_ROOT / 'battle-engine/src/main/resources/battle-config'
TABLES = ('hero_table.csv', 'skill_table.csv', 'skill_detail_table.csv', 'skill_effect_table.csv')
COUNTRIES = {1: '汉', 2: '魏', 3: '蜀', 4: '吴', 5: '群', 6: '晋'}
ARMIES = {1: '弓', 2: '步', 3: '骑'}
SKILL_TYPES = {1: '被动', 2: '指挥', 3: '主动', 4: '追击', 12: '被动', 13: '被动'}


def integer(value, default=0):
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default


@lru_cache(maxsize=4)
def load_table(name):
    if name not in TABLES:
        raise ValueError(f'未知配置表: {name}')
    with (CONFIG_DIR / name).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=1)
def hero_names():
    # 展示和历史战报不能仅保留当前已发布武将；模拟器自行应用可用性筛选。
    return {str(integer(row['heroid'])): row['name'].strip()
            for row in load_table('hero_table.csv')
            if integer(row['heroid']) > 0 and row.get('name', '').strip()
            and row['name'].strip() != '默认画像'}


@lru_cache(maxsize=1)
def skill_names():
    return {str(integer(row['skill_id'])): row['name'].strip()
            for row in load_table('skill_table.csv')
            if integer(row['skill_id']) > 0 and row.get('name', '').strip()}


@lru_cache(maxsize=1)
def official_metadata():
    path = CONFIG_DIR / 'official_imports.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'heroes': {}, 'skills': {}}


def project_browser_catalog(hero_rows, skill_rows, official=None):
    official = official or {'heroes': {}, 'skills': {}}
    heroes = {}
    for row in hero_rows:
        hero_id = integer(row['heroid'])
        name = row.get('name', '').strip()
        if hero_id < 100000 or not name or name == '默认画像':
            continue
        country = row.get('country_name') or COUNTRIES.get(integer(row.get('country')), '')
        army = ARMIES.get(integer(row.get('hero_type')), '')
        icon = integer(row.get('icon_hero_id')) or hero_id
        heroes[str(hero_id)] = {
            'id': hero_id, 'name': name, 'iconId': icon, 'country': country, 'type': army,
            'uniqueName': f'{name}-{country}-{army}',
            # 源表 quality 为从零开始的品质枚举，旧页面的 quality 表示星数。
            'quality': integer(row.get('quality')) + 1 if row.get('quality', '') != '' else 0,
            'rarity': {3: 'R', 4: 'SR', 5: 'SSR'}.get(integer(row.get('quality')), ''),
            'avatar': f'https://g0.gph.netease.com/ngsocial/community/stzb/cn/cards/cut/card_small_{icon}.jpg',
        }
        imported = official.get('heroes', {}).get(str(hero_id), {})
        if imported.get('image', {}).get('localUrl'):
            heroes[str(hero_id)]['avatar'] = imported['image']['localUrl']
            heroes[str(hero_id)]['sourceUrl'] = imported['url']
    skills = {
        str(integer(row['skill_id'])): {
            'name': row['name'].strip(),
            'type': SKILL_TYPES.get(integer(row.get('skill_type')), ''),
            'zfQuality': row.get('skill_quality_level', ''),
        }
        for row in skill_rows
        if integer(row['skill_id']) > 0 and row.get('name', '').strip()
    }
    for ident, imported in official.get('skills', {}).items():
        if ident in skills:
            skills[ident]['iconUrl'] = imported.get('image', {}).get('localUrl', '')
            skills[ident]['sourceUrl'] = imported['url']
    return {'heroes': heroes, 'skills': skills}


@lru_cache(maxsize=1)
def browser_catalog():
    return project_browser_catalog(load_table('hero_table.csv'), load_table('skill_table.csv'), official_metadata())


@lru_cache(maxsize=1)
def browser_script():
    catalog = browser_catalog()
    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return (
        '// 由 game_catalog.py 从引擎源表即时生成，请勿维护额外的 JSON/JS 副本。\n'
        f'const HERO_CFG = {encode(catalog["heroes"])};\n'
        f'const SKILL_CFG = {encode(catalog["skills"])};\n'
        "function getHero(id) { return HERO_CFG[String(id)] || {name:'武将'+id,avatar:'',rarity:'',quality:''}; }\n"
        "function getSkill(id) { return (SKILL_CFG[String(id)] || {}).name || '技能'+id; }\n"
    )
