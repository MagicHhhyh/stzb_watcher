"""局域网手机配对与战报增量交换。设备令牌固定绑定配对时选择的数据库。"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import threading
import time

from flask import jsonify, request


class CompanionError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def ensure_change_journal(conn):
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS companion_battle_changes(
            seq INTEGER PRIMARY KEY AUTOINCREMENT, battle_id INTEGER NOT NULL UNIQUE);
        CREATE TRIGGER IF NOT EXISTS companion_battle_insert AFTER INSERT ON battles_v2 BEGIN
            INSERT OR REPLACE INTO companion_battle_changes(battle_id) VALUES(NEW.battle_id);
        END;
        CREATE TRIGGER IF NOT EXISTS companion_battle_update AFTER UPDATE ON battles_v2 BEGIN
            INSERT OR REPLACE INTO companion_battle_changes(battle_id) VALUES(NEW.battle_id);
        END;
        INSERT INTO companion_battle_changes(battle_id)
            SELECT b.battle_id FROM battles_v2 b WHERE NOT EXISTS
                (SELECT 1 FROM companion_battle_changes c WHERE c.battle_id=b.battle_id) ORDER BY b.battle_id;
    ''')
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if 'attendance' in tables:
        columns = {row[1] for row in conn.execute('PRAGMA table_info(attendance)')}
        if 'profile_id' not in columns:
            conn.execute("ALTER TABLE attendance ADD COLUMN profile_id TEXT DEFAULT ''")
    for table in ('battle_heroes', 'battle_skills'):
        if table not in tables:
            continue
        for event in ('INSERT', 'UPDATE', 'DELETE'):
            source = 'OLD' if event == 'DELETE' else 'NEW'
            conn.execute(f'''CREATE TRIGGER IF NOT EXISTS companion_{table}_{event.lower()}
                AFTER {event} ON {table} BEGIN INSERT OR REPLACE INTO companion_battle_changes(battle_id)
                VALUES({source}.battle_id); END''')
    conn.commit()


def wire_report(conn, battle_id):
    cursor = conn.execute('SELECT * FROM battles_v2 WHERE battle_id=?', (battle_id,))
    values = cursor.fetchone()
    if values is None:
        return None
    row = dict(zip((x[0] for x in cursor.description), values))
    aliases = {'atk_name': 'attack_name', 'atk_uid': 'attack_role_id', 'atk_union': 'attack_union_name',
               'atk_unionid': 'attack_unionid', 'atk_hp': 'attack_hp', 'atk_advance': 'attack_advance',
               'atk_hero_type': 'attack_hero_type', 'atk_gear_info': 'attacker_gear_info',
               'def_name': 'defend_name', 'def_uid': 'defend_role_id', 'def_union': 'defend_union_name',
               'def_unionid': 'defend_unionid', 'def_level': 'defend_base_level', 'def_hp': 'defend_hp',
               'def_advance': 'defend_advance', 'def_hero_type': 'defend_hero_type',
               'def_gear_info': 'defender_gear_info', 'in_night': 'in_night_mode', 'is_npc': 'npc'}
    report = {key: value for key, value in row.items()
              if key not in ('source_file', 'time_str', 'captured_at', 'updated_at') and value is not None}
    for key, wire in aliases.items():
        if row.get(key) is not None:
            report[wire] = row[key]
    for side, prefix in (('atk', 'attack'), ('def', 'defend')):
        report[f'{prefix}_idu'] = row.get(f'{side}_idu') or str(row.get(f'{side}_team_id') or '')
        try:
            heroes = conn.execute('SELECT hero_id,level,max_hp,remain_hp,damage_taken FROM battle_heroes WHERE battle_id=? AND side=? AND hero_id>0 ORDER BY pos', (battle_id, side)).fetchall()
            old_count = len([s for s in str(report.get(f'{prefix}_all_hero_info') or '').split(';') if s.strip()])
            if len(heroes) > old_count:
                report[f'{prefix}_all_hero_info'] = ''.join(','.join(str(v or 0) for v in hero) + ';' for hero in heroes)
        except sqlite3.OperationalError:
            pass
    return report


class CompanionService:
    def __init__(self, root, current_profile, initialize, parse, upsert, notify=None):
        self.root, self.current_profile, self.initialize = Path(root), current_profile, initialize
        self.parse, self.upsert = parse, upsert
        self.notify = notify
        self.lock = threading.RLock()
        self.pairings = {}
        self.attempts = {}
        self.devices_path = self.root / '.companion_devices.json'
        self.initialized = set()

    def devices(self):
        if not self.devices_path.exists():
            return {}
        return json.loads(self.devices_path.read_text(encoding='utf-8'))

    def save_devices(self, devices):
        temp = self.devices_path.with_suffix('.tmp')
        temp.write_text(json.dumps(devices, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temp, self.devices_path)

    def open_pairing(self):
        profile = self.current_profile()
        if not profile or not profile.get('db_path') or not Path(profile['db_path']).is_file():
            raise CompanionError('请先在 PC 选择要互联的数据库', 409)
        code = f'{secrets.randbelow(1000000):06d}'
        with self.lock:
            self.pairings = {code: {'expires': time.time() + 300, 'profile': dict(profile)}}
        try:
            addresses = sorted({ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith('127.')})
        except OSError:
            addresses = []
        return {'code': code, 'expiresIn': 300, 'database': Path(profile['db_path']).name, 'addresses': addresses}

    def pair(self, body, address):
        code = str(body.get('code', ''))
        with self.lock:
            now = time.time()
            failures = [stamp for stamp in self.attempts.get(address, []) if stamp > now - 60]
            if len(failures) >= 5:
                raise CompanionError('配对尝试过多，请稍后重试', 429)
            pairing = self.pairings.get(code)
            if not pairing or pairing['expires'] < now:
                self.attempts[address] = failures + [now]
                raise CompanionError('配对码无效或已过期', 401)
            profile = pairing['profile']
            token = secrets.token_urlsafe(32)
            identity = secrets.token_hex(12)
            devices = self.devices()
            devices[hashlib.sha256(token.encode()).hexdigest()] = {
                'id': identity, 'database': profile['db_path'], 'profileId': profile.get('profile_id', ''),
                'name': str(body.get('deviceName') or 'Android')[:80], 'createdAt': int(now),
            }
            self.save_devices(devices)
            self.pairings.pop(code, None)
            return {'token': token, 'deviceId': identity, 'database': Path(profile['db_path']).name, 'protocolVersion': 1}

    def authorize(self, token):
        if not token:
            raise CompanionError('手机未配对', 401)
        device = self.devices().get(hashlib.sha256(token.encode()).hexdigest())
        if not device:
            raise CompanionError('配对已失效，请重新配对', 401)
        if not Path(device['database']).is_file():
            raise CompanionError('配对数据库已不存在，请重新选择并配对', 409)
        return device

    def connection(self, device):
        path = device['database']
        with self.lock:
            if path not in self.initialized:
                self.initialize(path)
                conn = sqlite3.connect(path, timeout=15)
                try:
                    ensure_change_journal(conn)
                finally:
                    conn.close()
                self.initialized.add(path)
        conn = sqlite3.connect(path, timeout=15)
        return conn

    def pull(self, device, after, limit):
        conn = self.connection(device)
        try:
            changes = conn.execute('SELECT seq,battle_id FROM companion_battle_changes WHERE seq>? ORDER BY seq LIMIT ?', (after, limit + 1)).fetchall()
            page = changes[:limit]
            records = [{'seq': seq, 'payload': wire_report(conn, ident)} for seq, ident in page]
            return {'records': [r for r in records if r['payload']], 'nextCursor': page[-1][0] if page else after,
                    'hasMore': len(changes) > limit, 'database': Path(device['database']).name}
        finally:
            conn.close()

    def push(self, device, records):
        if not isinstance(records, list) or len(records) > 100:
            raise CompanionError('每批最多同步100条战报')
        parsed = []
        for record in records:
            if not isinstance(record, dict) or not isinstance(record.get('payload'), dict):
                raise CompanionError('战报格式不正确')
            report = record['payload']
            if not isinstance(report.get('battle_id'), int) or report['battle_id'] <= 0:
                raise CompanionError('战报ID不正确')
            rows = self.parse([0, [report]], 'phone-sync')
            if len(rows) != 1:
                raise CompanionError('战报内容无法解析')
            parsed.append(rows[0])
        conn = self.connection(device)
        try:
            before = conn.execute('SELECT COALESCE(MAX(seq),0) FROM companion_battle_changes').fetchone()[0]
            for row in parsed:
                self.upsert(conn, row, profile_id=device.get('profileId', ''))
            conn.commit()
            after = conn.execute('SELECT COALESCE(MAX(seq),0) FROM companion_battle_changes').fetchone()[0]
            if after > before and self.notify:
                self.notify(len(parsed))
            return {'accepted': len(parsed), 'database': Path(device['database']).name}
        finally:
            conn.close()


def register_companion_api(app, root, current_profile, initialize, parse, upsert, notify=None):
    service = CompanionService(root, current_profile, initialize, parse, upsert, notify)

    def respond(fn):
        try:
            return jsonify({'ok': True, **fn()})
        except CompanionError as error:
            return jsonify({'ok': False, 'error': str(error)}), error.status
        except sqlite3.Error:
            app.logger.exception('互联数据库操作失败')
            return jsonify({'ok': False, 'error': '数据库暂不可用，同步进度未确认，请稍后重试'}), 503

    def device():
        return service.authorize(request.headers.get('X-STZB-Sync', ''))

    @app.route('/api/companion/pairing', methods=['POST'])
    def companion_open_pairing():
        origin = request.headers.get('Origin')
        if request.remote_addr not in ('127.0.0.1', '::1') or (origin and origin != request.host_url.rstrip('/')):
            return jsonify({'ok': False, 'error': '请在电脑本机浏览器生成配对码'}), 403
        return respond(service.open_pairing)

    @app.route('/api/companion/pair', methods=['POST'])
    def companion_pair():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({'ok': False, 'error': '需要JSON对象'}), 400
        return respond(lambda: service.pair(body, request.remote_addr))

    @app.route('/api/companion/status')
    def companion_status():
        return respond(lambda: {'database': Path(device()['database']).name, 'protocolVersion': 1})

    @app.route('/api/companion/battles', methods=['GET', 'POST'])
    def companion_battles():
        if request.method == 'POST':
            if request.content_length and request.content_length > 8 * 1024 * 1024:
                return jsonify({'ok': False, 'error': '同步批次过大'}), 413
            body = request.get_json(silent=True)
            return respond(lambda: service.push(device(), body.get('records') if isinstance(body, dict) else None))
        def pull():
            try:
                after, limit = int(request.args.get('after', '0')), int(request.args.get('limit', '100'))
            except ValueError:
                raise CompanionError('游标或批大小不正确')
            if after < 0 or not 1 <= limit <= 100:
                raise CompanionError('游标或批大小超出范围')
            return service.pull(device(), after, limit)
        return respond(pull)

    return service
