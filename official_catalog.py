"""官网 HTML 资料导入：只提取页面明确给出的字段，不执行网页脚本。"""
import csv
import hashlib
import io
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

from scripts.sync_game_catalog import outputs, synchronize


IMPORT_LOCK = threading.RLock()
PAGE_HOST = 'stzb.163.com'
IMAGE_HOSTS = {'g0.gph.netease.com', 'stzb.res.netease.com'}
PAGE_LIMIT = 2 * 1024 * 1024
IMAGE_LIMIT = 8 * 1024 * 1024


class ImportFailure(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def source_url(url):
    parsed = urllib.parse.urlsplit(str(url))
    match = re.fullmatch(r'/(herolist|jinenglist)/([1-9]\d{5})\.html', parsed.path)
    if (parsed.scheme != 'https' or parsed.netloc != PAGE_HOST or not match
            or parsed.query or parsed.fragment):
        raise ImportFailure('请提供 https://stzb.163.com/herolist/武将ID.html 或 jinenglist/战法ID.html 的官网地址')
    return ('heroes' if match[1] == 'herolist' else 'skills'), int(match[2])


def image_url(url):
    parsed = urllib.parse.urlsplit(str(url))
    if (parsed.scheme != 'https' or parsed.hostname not in IMAGE_HOSTS
            or parsed.netloc != parsed.hostname or not parsed.path.startswith('/')
            or not re.search(r'\.(?:jpg|jpeg|png|webp)$', parsed.path, re.I)):
        raise ImportFailure('官网图片地址不受支持')


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, validator):
        self.validator = validator

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.validator(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, is_image=False):
    expected = None if is_image else source_url(url)
    def validator(target):
        if is_image:
            image_url(target)
        elif source_url(target) != expected:
            raise ImportFailure('官网重定向到了其他条目，无法确认资料 ID', 422)
    validator(url)
    limit = IMAGE_LIMIT if is_image else PAGE_LIMIT
    opener = urllib.request.build_opener(RestrictedRedirect(validator))
    request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 STZB-Catalog/1.0', 'Accept-Encoding': 'identity'})
    try:
        with opener.open(request, timeout=15) as response:
            validator(response.geturl())
            data = response.read(limit + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise ImportFailure(f'无法读取官网资源: {error}', 502) from error
    if len(data) > limit:
        raise ImportFailure('官网资源超过大小限制', 502)
    return data


class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def has_class(self, name):
        return name in self.attrs.get('class', '').split()

    def all(self, predicate):
        for child in self.children:
            if isinstance(child, Node):
                if predicate(child):
                    yield child
                yield from child.all(predicate)

    def text(self):
        if self.tag == 'br':
            return '\n'
        return ''.join(child.text() if isinstance(child, Node) else child for child in self.children)


class Document(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def text(node):
    return re.sub(r'\s+', ' ', node.text()).strip() if node else ''


def first(node, predicate):
    return next(node.all(predicate), None)


def parse_page(url, html):
    kind, ident = source_url(url)
    document = Document(html)
    content = first(document.root, lambda n: n.has_class('role-content'))
    if content is None:
        raise ImportFailure('页面缺少资料正文，可能是错误页或官网结构已经变化', 422)
    heading = text(first(content, lambda n: n.tag == 'h1'))
    if not heading:
        raise ImportFailure('无法识别资料名称', 422)
    role_id = first(document.root, lambda n: n.attrs.get('id') == 'role_id')
    if role_id and text(role_id) != str(ident):
        raise ImportFailure('官网页面中的武将 ID 与网址不一致', 422)
    description = text(first(content, lambda n: n.has_class('desc')))
    values = {}
    for span in content.all(lambda n: n.tag == 'span'):
        label, separator, value = text(span).partition('：')
        if not separator:
            label, separator, value = text(span).partition(':')
        if separator:
            values[label.strip().lower()] = value.strip()
    fields, details = {}, {}
    if kind == 'heroes':
        match = re.fullmatch(r'(.+)-([汉魏蜀吴群晋])-([弓步骑])', heading)
        if not match:
            raise ImportFailure('无法识别武将名称、阵营或兵种', 422)
        name, country, army = match.groups()
        fields.update(name=name, country=str({'汉': 1, '魏': 2, '蜀': 3, '吴': 4, '群': 5, '晋': 6}[country]),
                      country_name=country, hero_type=str({'弓': 1, '步': 2, '骑': 3}[army]), description=description)
        for label, field, scale in (('cost', 'cost', 10), ('攻击距离', 'hit_range', 1),
                                   ('初始攻击', 'attack_base', 100), ('初始防御', 'defence_base', 100),
                                   ('初始谋略', 'intel_base', 100), ('初始速度', 'speed_base', 100),
                                   ('初始攻城', 'destroy_base', 100)):
            if label in values:
                number = re.fullmatch(r'\d+(?:\.\d+)?', values[label])
                if not number:
                    raise ImportFailure(f'无法识别武将属性: {label}', 422)
                fields[field] = str(int(Decimal(number[0]) * scale))
        classes = ' '.join(n.attrs.get('class', '') for n in content.all(lambda n: n.tag == 'i'))
        star = re.search(r'\brole-img-mask-0?([1-6])\b', classes)
        if not star:
            star = re.search(r'\bstar-([1-6])\b', classes)
        if star:
            fields['quality'] = str(int(star[1]) - 1)
            fields['quality_name'] = '一二三四五六'[int(star[1]) - 1] + '星'
        for group in content.all(lambda n: n.tag == 'dl' and n.has_class('group')):
            label = text(first(group, lambda n: n.tag == 'dt')).rstrip('：:')
            details[label] = text(first(group, lambda n: n.tag == 'dd'))
        image = first(content, lambda n: n.tag == 'img' and re.search(r'card_(?:medium|long)_\d+\.jpg', n.attrs.get('src', '')))
    else:
        fields.update(name=heading, description=description, brief_description=description)
        for label, field in (('战法品质', 'skill_quality_level'), ('有效距离', 'hit_range'), ('目标群体', 'target_description')):
            if label in values:
                fields[field] = values[label]
        skill_type = values.get('战法类型')
        if skill_type not in ('被动', '指挥', '主动', '追击'):
            raise ImportFailure('无法识别战法类型', 422)
        fields['skill_type'] = str({'被动': 1, '指挥': 2, '主动': 3, '追击': 4}[skill_type])
        troop_types = [n.attrs['alt'] for n in content.all(lambda n: n.tag == 'img' and n.attrs.get('alt') in ('弓', '步', '骑'))]
        details['兵种类型'] = list(dict.fromkeys(troop_types))
        probability = re.fullmatch(r'(\d+(?:\.\d+)?)%', values.get('发动几率', ''))
        if probability:
            if Decimal(probability[1]) > 100:
                raise ImportFailure('战法发动概率超出范围', 422)
            fields['probability_max'] = str(int(Decimal(probability[1])))
        if fields.get('skill_quality_level') not in ('S', 'A', 'B', 'C', 'D'):
            raise ImportFailure('无法识别战法品质', 422)
        if fields.get('hit_range') and not fields['hit_range'].isdigit():
            raise ImportFailure('无法识别战法有效距离', 422)
        image = first(content, lambda n: n.tag == 'img' and n.has_class('role-img'))
    if image is None:
        raise ImportFailure('页面缺少可识别的展示图片', 422)
    picture = urllib.parse.urljoin(url, image.attrs.get('src', ''))
    image_url(picture)
    if kind == 'heroes':
        fields['icon_hero_id'] = re.search(r'card_(?:medium|long)_(\d+)\.jpg', picture)[1]
    return {'kind': kind, 'id': ident, 'name': fields['name'], 'fields': fields,
            'details': details, 'imageUrl': picture, 'sourceUrl': url,
            'warnings': ['官网页面未提供完整的成长值、关联 ID 或战法执行规则；缺失字段不会推测或覆盖已有值。',
                         '新条目先用于名称识别和资料展示，不自动启用战斗模拟。']}


def read_json(path, default):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.import.tmp')
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def image_extension(data):
    if data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9'):
        return '.jpg'
    if data.startswith(b'\x89PNG\r\n\x1a\n') and b'IEND' in data[-24:]:
        return '.png'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    raise ImportFailure('下载内容不是支持的 JPEG、PNG 或 WebP 图片', 422)


class OfficialCatalogImporter:
    def __init__(self, root, fetch=download, refresh=None):
        self.root, self.fetch, self.refresh = Path(root), fetch, refresh
        self.config = self.root / 'battle-engine/src/main/resources/battle-config'

    def _rows(self, kind):
        path = self.config / ('hero_table.csv' if kind == 'heroes' else 'skill_table.csv')
        with path.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            return path, reader.fieldnames, list(reader)

    def preview(self, url):
        source_url(url)
        raw = self.fetch(url)
        try:
            parsed = parse_page(url, raw.decode('utf-8-sig'))
        except UnicodeDecodeError as error:
            raise ImportFailure('官网页面不是有效的 UTF-8 文本', 422) from error
        parsed['sourceSha256'] = hashlib.sha256(raw).hexdigest()
        with IMPORT_LOCK:
            _, _, rows = self._rows(parsed['kind'])
            key = 'heroid' if parsed['kind'] == 'heroes' else 'skill_id'
            existing = next((r for r in rows if r[key] == str(parsed['id'])), None)
            parsed['exists'] = existing is not None
            parsed['changes'] = {k: {'before': existing.get(k, '') if existing else '', 'after': v}
                                 for k, v in parsed['fields'].items()
                                 if v != '' and (existing is None or existing.get(k, '') != v)}
        return parsed

    def import_url(self, url, expected_sha=None, overwrite=False):
        parsed = self.preview(url)
        if expected_sha and expected_sha != parsed['sourceSha256']:
            raise ImportFailure('官网页面内容已变化，请重新预览', 409)
        if parsed['exists'] and not overwrite:
            raise ImportFailure('该 ID 已存在；如需更新，请重新预览并显式设置 overwrite=true', 409)
        image_data = self.fetch(parsed['imageUrl'], is_image=True)
        suffix = image_extension(image_data)
        image = self.root / 'static/catalog-images' / parsed['kind'] / (str(parsed['id']) + suffix)
        ledger = self.config / 'official_imports.json'
        with IMPORT_LOCK:
            path, columns, rows = self._rows(parsed['kind'])
            key = 'heroid' if parsed['kind'] == 'heroes' else 'skill_id'
            existing = next((r for r in rows if r[key] == str(parsed['id'])), None)
            if existing and not overwrite:
                raise ImportFailure('该 ID 已存在；如需更新，请重新预览并显式设置 overwrite=true', 409)
            row = dict(existing) if existing else {column: '' for column in columns}
            row.update({k: v for k, v in parsed['fields'].items() if k in columns and v != ''})
            row[key] = str(parsed['id'])
            row['_key'] = str(parsed['id'])
            if parsed['kind'] == 'heroes' and not existing:
                row['is_release'] = '0'
            metadata = read_json(ledger, {'heroes': {}, 'skills': {}})
            previous = metadata.get(parsed['kind'], {}).get(str(parsed['id']), {})
            record = {'url': url, 'sha256': parsed['sourceSha256'],
                      'importedAt': datetime.now(timezone.utc).isoformat(),
                      'fields': list(parsed['fields']), 'displayOnly': previous.get('displayOnly', not bool(existing)),
                      'image': {'sourceUrl': parsed['imageUrl'], 'sha256': hashlib.sha256(image_data).hexdigest(),
                                'localUrl': '/' + image.relative_to(self.root).as_posix()},
                      'details': parsed['details']}
            metadata.setdefault(parsed['kind'], {})[str(parsed['id'])] = record
            updated = [row if r[key] == str(parsed['id']) else r for r in rows] if existing else rows + [row]
            buffer = io.StringIO(newline='')
            writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator='\r\n')
            writer.writeheader()
            writer.writerows(updated)
            affected = set(outputs(self.root)) | {path, ledger, image}
            snapshot = self.root / 'data/intelligence/client-9.2.2'
            affected.update(snapshot / name for name in ('manifest.json', 'checksums.sha256', 'land_intelligence_rules.json', 'world_scene_schema.json'))
            affected.add(self.root / 'astzb/battle-engine-android/src/main/resources/battle-config/official_imports.json')
            before = {target: target.read_bytes() if target.exists() else None for target in affected}
            try:
                atomic_write(image, image_data)
                encoding = 'utf-8-sig' if before[path].startswith(b'\xef\xbb\xbf') else 'utf-8'
                atomic_write(path, buffer.getvalue().encode(encoding))
                atomic_write(ledger, (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
                synchronize(self.root, write=True)
                if self.refresh:
                    self.refresh()
            except Exception:
                for target, original in before.items():
                    if original is None:
                        target.unlink(missing_ok=True)
                    else:
                        atomic_write(target, original)
                if self.refresh:
                    self.refresh()
                raise
            return {**parsed, 'exists': bool(existing), 'imported': True,
                    'imageLocalUrl': record['image']['localUrl'], 'displayOnly': record['displayOnly'],
                    'action': 'updated' if existing else 'created'}
