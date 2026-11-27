from __future__ import annotations

import json
import sqlite3
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence

import sim_data

from .world_service import freshness


ARMY_STATES = {
    0: ("normal", "待命", "stationary", False),
    1: ("expedition", "出征中", "moving", True),
    2: ("reside-going", "驻守前往", "moving", True),
    3: ("reinforce-going", "增援前往", "moving", True),
    4: ("returning", "返回中", "moving", True),
    5: ("reside", "驻守", "stationary", False),
    6: ("reinforce", "增援", "stationary", False),
    25: ("stay", "停留", "stationary", False),
}

UNKNOWN_PORTRAIT = "/static/hero-portraits/placeholder.svg"


def army_state_meta(state: int) -> Dict[str, Any]:
    state = _int(state)
    row = ARMY_STATES.get(state)
    if row is None:
        return {
            "key": "unknown",
            "label": f"状态 {state}",
            "category": "unknown",
            "isMoving": False,
        }
    key, label, category, is_moving = row
    return {
        "key": key,
        "label": label,
        "category": category,
        "isMoving": is_moving,
    }


class LiveArmyService:
    def __init__(self, connection: sqlite3.Connection, *, now_ms=None) -> None:
        self.connection = connection
        self.connection.row_factory = sqlite3.Row
        self._now_ms = now_ms
        self._tables = _table_names(connection)
        self._columns: Dict[str, set] = {}
        self._hero_meta = sim_data.hero_index()
        self._skill_meta = sim_data.skill_index()

    def snapshot(self, offline_minutes: int = 10) -> Dict[str, Any]:
        now_ms = self.now_ms()
        if "world_armies" not in self._tables:
            return self._empty_snapshot(now_ms)

        current_rows = self._army_rows(current=True)
        offline_rows = self._army_rows(
            current=False,
            minimum_deleted_at_ms=now_ms - max(0, int(offline_minutes)) * 60_000,
            include_offline=bool(offline_minutes),
        )
        all_rows = current_rows + offline_rows
        lineup_by_army = self._lineups(all_rows)

        current = [
            self._project_army(row, lineup_by_army, now_ms, offline=False)
            for row in current_rows
        ]
        recent_offline = [
            self._project_army(row, lineup_by_army, now_ms, offline=True)
            for row in offline_rows
        ]
        current.sort(key=lambda row: (row["armyId"]))
        recent_offline.sort(
            key=lambda row: (
                -_int(row.get("offline", {}).get("deletedAtMs")),
                row["armyId"],
            )
        )

        version = self._current_version()
        moving = sum(1 for row in current if row["isMoving"])
        stationary = sum(
            1 for row in current if row["stateCategory"] == "stationary"
        )
        stale_current = sum(
            1 for row in current if row["source"]["isStale"]
        )
        usable_current = sum(
            1
            for row in current
            if row["source"]["freshness"] in ("fresh", "aging")
        )
        exact = sum(
            1 for row in current if row["lineup"]["status"] == "exact"
        )
        inferred = sum(
            1 for row in current if row["lineup"]["status"] == "inferred"
        )
        observed_at_ms = _int(version["observed_at_ms"])
        return {
            "ok": True,
            "generatedAtMs": now_ms,
            "worldStateVersion": version["version"],
            "worldStateObservedAtMs": observed_at_ms,
            "worldStateAgeMs": _age_ms(observed_at_ms, now_ms),
            "freshness": freshness(observed_at_ms, now_ms),
            "completeness": version["completeness"],
            "summary": {
                "current": len(current),
                "usableCurrent": usable_current,
                "staleCurrent": stale_current,
                "moving": moving,
                "stationary": stationary,
                "exactLineups": exact,
                "inferredLineups": inferred,
                "unknownLineups": len(current) - exact - inferred,
                "recentOffline": len(recent_offline),
            },
            "bounds": _bounds_for_armies(current),
            "current": current,
            "recentOffline": recent_offline,
        }

    def now_ms(self) -> int:
        if callable(self._now_ms):
            return int(self._now_ms())
        if self._now_ms is not None:
            return int(self._now_ms)
        return int(time.time() * 1000)

    def _empty_snapshot(self, now_ms: int) -> Dict[str, Any]:
        return {
            "ok": True,
            "generatedAtMs": now_ms,
            "worldStateVersion": 0,
            "worldStateObservedAtMs": 0,
            "worldStateAgeMs": 0,
            "freshness": "unknown",
            "completeness": "uninitialized",
            "summary": {
                "current": 0,
                "usableCurrent": 0,
                "staleCurrent": 0,
                "moving": 0,
                "stationary": 0,
                "exactLineups": 0,
                "inferredLineups": 0,
                "unknownLineups": 0,
                "recentOffline": 0,
            },
            "bounds": None,
            "current": [],
            "recentOffline": [],
        }

    def _current_version(self) -> Dict[str, Any]:
        if "world_state_versions" not in self._tables:
            return {
                "version": 0,
                "observed_at_ms": 0,
                "completeness": "unknown",
            }
        row = self.connection.execute(
            """
            SELECT version, observed_at_ms, completeness
            FROM world_state_versions
            ORDER BY version DESC
            LIMIT 1
            """
        ).fetchone()
        if row is None:
            return {
                "version": 0,
                "observed_at_ms": 0,
                "completeness": "uninitialized",
            }
        return dict(row)

    def _army_rows(
        self,
        *,
        current: bool,
        minimum_deleted_at_ms: int = 0,
        include_offline: bool = True,
    ) -> List[sqlite3.Row]:
        if not current and (
            not include_offline or "world_scene_packets" not in self._tables
        ):
            return []

        users = "world_map_users" in self._tables
        unions = "world_unions" in self._tables
        tiles = "world_tiles" in self._tables
        marches = "world_real_marches" in self._tables
        packets = "world_scene_packets" in self._tables

        select = [
            "a.*",
            (
                "source_packet.observed_at_ms AS source_observed_at_ms,"
                "source_packet.cmd_id AS source_cmd_id,"
                "source_packet.server_order_id AS source_server_order_id"
                if packets
                else "0 AS source_observed_at_ms,0 AS source_cmd_id,"
                "0 AS source_server_order_id"
            ),
            (
                "deleted_packet.observed_at_ms AS deleted_at_ms,"
                "deleted_packet.cmd_id AS deleted_cmd_id,"
                "deleted_packet.server_order_id AS deleted_server_order_id"
                if packets
                else "0 AS deleted_at_ms,0 AS deleted_cmd_id,"
                "0 AS deleted_server_order_id"
            ),
            (
                "u.name AS owner_name,u.union_id AS owner_union_id,"
                "u.union_name AS owner_user_union_name"
                if users
                else "'' AS owner_name,0 AS owner_union_id,"
                "'' AS owner_user_union_name"
            ),
            (
                "un.name AS resolved_union_name"
                if unions and users
                else "'' AS resolved_union_name"
            ),
            (
                "t.name AS target_name,t.force AS target_force,"
                "t.union_id AS target_union_id"
                if tiles
                else "'' AS target_name,0 AS target_force,"
                "0 AS target_union_id"
            ),
            (
                "m.last_wid AS march_last_wid,"
                "m.current_wid AS march_current_wid,"
                "m.next_wid AS march_next_wid,"
                "m.start_time AS march_start_time,"
                "m.next_time AS march_next_time,"
                "m.end_time AS march_end_time,"
                "m.path_id AS march_path_id,"
                "m.unit_time_cost AS march_unit_time_cost,"
                "m.march_type AS march_type,"
                "m.belong_id AS march_belong_id"
                if marches
                else "0 AS march_last_wid,0 AS march_current_wid,"
                "0 AS march_next_wid,0 AS march_start_time,"
                "0 AS march_next_time,0 AS march_end_time,"
                "0 AS march_path_id,0 AS march_unit_time_cost,"
                "0 AS march_type,0 AS march_belong_id"
            ),
        ]
        joins = []
        if packets:
            joins.extend(
                (
                    "LEFT JOIN world_scene_packets source_packet "
                    "ON source_packet.seq=a.source_seq",
                    "LEFT JOIN world_scene_packets deleted_packet "
                    "ON deleted_packet.seq=a.deleted_at_seq",
                )
            )
        if users:
            joins.append(
                "LEFT JOIN world_map_users u ON u.user_id=a.user_id"
            )
        if unions and users:
            joins.append(
                "LEFT JOIN world_unions un ON un.union_id=u.union_id"
            )
        if tiles:
            joins.append("LEFT JOIN world_tiles t ON t.wid=a.wid_to")
        if marches:
            joins.append(
                "LEFT JOIN world_real_marches m "
                "ON m.real_march_id=a.real_march_id"
            )

        parameters: List[Any] = []
        if current:
            where = "a.deleted_at_seq IS NULL"
        else:
            where = (
                "a.deleted_at_seq IS NOT NULL "
                "AND COALESCE(deleted_packet.observed_at_ms,0)>=?"
            )
            parameters.append(int(minimum_deleted_at_ms))
        sql = (
            f"SELECT {','.join(select)} FROM world_armies a "
            f"{' '.join(joins)} WHERE {where} ORDER BY a.army_id"
        )
        return self.connection.execute(sql, parameters).fetchall()

    def _project_army(
        self,
        row: sqlite3.Row,
        lineup_by_army: Dict[int, Dict[str, Any]],
        now_ms: int,
        *,
        offline: bool,
    ) -> Dict[str, Any]:
        item = dict(row)
        army_id = _int(item.get("army_id"))
        state = _int(item.get("state"))
        state_meta = army_state_meta(state)
        march_id = _int(item.get("real_march_id"))
        march_current = _int(item.get("march_current_wid"))
        if march_id and march_current:
            current_wid = march_current
            location_source = "real-march"
        elif _int(item.get("stay_wid")):
            current_wid = _int(item.get("stay_wid"))
            location_source = "stay"
        elif _int(item.get("reside_wid")):
            current_wid = _int(item.get("reside_wid"))
            location_source = "reside"
        elif _int(item.get("wid_from")):
            current_wid = _int(item.get("wid_from"))
            location_source = "from"
        else:
            current_wid = 0
            location_source = "unknown"

        march = None
        if march_id and any(
            _int(item.get(key))
            for key in (
                "march_current_wid",
                "march_next_wid",
                "march_end_time",
            )
        ):
            march = {
                "realMarchId": march_id,
                "lastWid": _int(item.get("march_last_wid")),
                "currentWid": march_current,
                "nextWid": _int(item.get("march_next_wid")),
                "startTime": _int(item.get("march_start_time")),
                "nextTime": _int(item.get("march_next_time")),
                "endTime": _int(item.get("march_end_time")),
                "pathId": _int(item.get("march_path_id")),
                "unitTimeCost": _int(
                    item.get("march_unit_time_cost")
                ),
                "marchType": _int(item.get("march_type")),
                "belongId": _int(item.get("march_belong_id")),
            }

        source_observed_at_ms = _int(item.get("source_observed_at_ms"))
        source_freshness = freshness(source_observed_at_ms, now_ms)
        source = {
            "seq": _int(item.get("source_seq")),
            "observedAtMs": source_observed_at_ms,
            "ageMs": _age_ms(source_observed_at_ms, now_ms),
            "freshness": source_freshness,
            "isStale": source_freshness == "stale",
            "cmdId": _int(item.get("source_cmd_id")),
            "serverOrderId": _int(
                item.get("source_server_order_id")
            ),
        }
        deleted_at_ms = _int(item.get("deleted_at_ms"))
        offline_model = None
        if offline:
            deleted_cmd = _int(item.get("deleted_cmd_id"))
            offline_model = {
                "deletedAtMs": deleted_at_ms,
                "ageMs": max(0, now_ms - deleted_at_ms),
                "sourceCmd": deleted_cmd,
                "sourceLabel": _offline_source_label(deleted_cmd),
                "serverOrderId": _int(
                    item.get("deleted_server_order_id")
                ),
            }

        owner_union_name = str(
            item.get("resolved_union_name")
            or item.get("owner_user_union_name")
            or ""
        )
        end_time = (
            march["endTime"]
            if march is not None and march["endTime"]
            else _int(item.get("end_time"))
        )
        next_time = (
            march["nextTime"] if march is not None else 0
        )
        begin_time = (
            march["startTime"]
            if march is not None and march["startTime"]
            else _int(item.get("begin_time"))
        )
        return {
            "armyId": army_id,
            "userId": _int(item.get("user_id")),
            "ownerName": str(item.get("owner_name") or ""),
            "ownerUnionId": _int(item.get("owner_union_id")),
            "ownerUnionName": owner_union_name,
            "state": state,
            "stateKey": state_meta["key"],
            "stateLabel": state_meta["label"],
            "stateCategory": state_meta["category"],
            "isMoving": state_meta["isMoving"],
            "source": source,
            "location": {
                "currentWid": current_wid,
                "nextWid": _int(item.get("march_next_wid")),
                "targetWid": _int(item.get("wid_to")),
                "fromWid": _int(item.get("wid_from")),
                "resideWid": _int(item.get("reside_wid")),
                "stayWid": _int(item.get("stay_wid")),
                "source": location_source,
            },
            "timing": {
                "beginTime": begin_time,
                "nextTime": next_time,
                "endTime": end_time,
            },
            "march": march,
            "morale": _int(item.get("morale")),
            "armyHeroType": str(item.get("army_hero_type") or ""),
            "targetType": _int(item.get("target_type")),
            "target": {
                "name": str(item.get("target_name") or ""),
                "force": _int(item.get("target_force")),
                "unionId": _int(item.get("target_union_id")),
            },
            "buffIds": str(item.get("buff_ids") or ""),
            "obstacleWid": _int(item.get("obstacle_wid")),
            "battleShow": str(item.get("battle_show") or ""),
            "lineup": lineup_by_army.get(
                army_id, _unknown_lineup()
            ),
            "offline": offline_model,
        }

    def _lineups(
        self, army_rows: Sequence[sqlite3.Row]
    ) -> Dict[int, Dict[str, Any]]:
        army_by_id = {
            _int(row["army_id"]): dict(row)
            for row in army_rows
            if _int(row["army_id"])
        }
        army_ids = sorted(army_by_id)
        if not army_ids:
            return {}

        result: Dict[int, Dict[str, Any]] = {}
        if "latest_complete_lineups" in self._tables:
            placeholders = ",".join("?" for _ in army_ids)
            indexed_rows = self.connection.execute(
                f"""
                SELECT * FROM latest_complete_lineups
                WHERE team_id IN ({placeholders})
                ORDER BY team_id, battle_time DESC, battle_id DESC
                """,
                army_ids,
            ).fetchall()
            for raw_row in indexed_rows:
                row = dict(raw_row)
                army_id = _int(row.get("team_id"))
                if army_id in result:
                    continue
                side = str(row.get("side") or "")
                lineup_row = {
                    "battle_id": row.get("battle_id"),
                    "time": row.get("battle_time"),
                    "time_str": row.get("battle_time_text"),
                    "all_skill_info": row.get("all_skill_info"),
                    f"{side}_team_id": army_id,
                    f"{side}_hero1_id": row.get("hero1_id"),
                    f"{side}_hero2_id": row.get("hero2_id"),
                    f"{side}_hero3_id": row.get("hero3_id"),
                    f"{side}_hero1_level": row.get("hero1_level"),
                    f"{side}_hero2_level": row.get("hero2_level"),
                    f"{side}_hero3_level": row.get("hero3_level"),
                    f"{side}_hero1_star": row.get("hero1_star"),
                    f"{side}_hero2_star": row.get("hero2_star"),
                    f"{side}_hero3_star": row.get("hero3_star"),
                }
                lineup = self._lineup_from_battle(lineup_row, side, "exact")
                if lineup is not None:
                    result[army_id] = lineup
        elif "battles_v2" in self._tables:
            columns = self._table_columns("battles_v2")
            required = {"battle_id", "time", "atk_team_id", "def_team_id"}
            if not required.issubset(columns):
                return {}
            select_columns = self._lineup_select_columns(columns)
            placeholders = ",".join("?" for _ in army_ids)
            rows = self.connection.execute(
                f"""
                SELECT {','.join(select_columns)}
                FROM battles_v2
                WHERE atk_team_id IN ({placeholders})
                   OR def_team_id IN ({placeholders})
                ORDER BY COALESCE(time,0) DESC, battle_id DESC
                """,
                army_ids + army_ids,
            ).fetchall()
            army_id_set = set(army_ids)
            for raw_row in rows:
                row = dict(raw_row)
                for army_id, side in (
                    (_int(row.get("atk_team_id")), "atk"),
                    (_int(row.get("def_team_id")), "def"),
                ):
                    if army_id in army_id_set and army_id not in result:
                        lineup = self._lineup_from_battle(row, side, "exact")
                        if lineup is not None and lineup["complete"]:
                            result[army_id] = lineup

        unmatched = [
            (army_id, army)
            for army_id, army in army_by_id.items()
            if army_id not in result and str(army.get("owner_name") or "").strip()
        ]
        if not unmatched:
            return result

        owner_names = sorted(
            {str(army.get("owner_name") or "").strip() for _, army in unmatched}
        )
        observed_at_seconds = [
            _int(army.get("source_observed_at_ms")) // 1000
            for _, army in unmatched
            if _int(army.get("source_observed_at_ms"))
        ]
        if not owner_names or not observed_at_seconds:
            return result
        window_seconds = 48 * 60 * 60
        minimum_time = max(0, min(observed_at_seconds) - window_seconds)
        maximum_time = max(observed_at_seconds) + window_seconds
        owner_placeholders = ",".join("?" for _ in owner_names)

        if "latest_complete_lineups" in self._tables:
            # 首先需要查询 battles_v2 获取 hero_type 信息
            battles_columns = self._table_columns("battles_v2") if "battles_v2" in self._tables else set()
            has_hero_type = {"atk_hero_type", "def_hero_type"}.issubset(battles_columns)

            print(f"[DEBUG] battles_v2 存在: {'battles_v2' in self._tables}")
            print(f"[DEBUG] has_hero_type: {has_hero_type}")

            inferred_rows = self.connection.execute(
                f"""
                SELECT * FROM latest_complete_lineups
                WHERE player_name IN ({owner_placeholders})
                  AND battle_time BETWEEN ? AND ?
                ORDER BY battle_time DESC, battle_id DESC
                """,
                owner_names + [minimum_time, maximum_time],
            ).fetchall()

            # 如果有 hero_type 信息，查询对应的战报获取兵种数据
            hero_type_by_battle = {}
            if has_hero_type and inferred_rows:
                battle_ids = list(set(row["battle_id"] for row in inferred_rows if row["battle_id"]))
                if battle_ids:
                    placeholders = ",".join("?" for _ in battle_ids)
                    battle_rows = self.connection.execute(
                        f"""
                        SELECT battle_id, atk_hero_type, def_hero_type
                        FROM battles_v2
                        WHERE battle_id IN ({placeholders})
                        """,
                        battle_ids,
                    ).fetchall()
                    print(f"[DEBUG] 查询 battles_v2: {len(battle_ids)} 个 battle_id, 返回 {len(battle_rows)} 条记录")
                    for b_row in battle_rows:
                        hero_type_by_battle[b_row["battle_id"]] = {
                            "atk": b_row["atk_hero_type"],
                            "def": b_row["def_hero_type"],
                        }
                    print(f"[DEBUG] hero_type_by_battle 大小: {len(hero_type_by_battle)}")
                    if len(hero_type_by_battle) > 0:
                        # 打印第一个示例
                        sample_bid = list(hero_type_by_battle.keys())[0]
                        print(f"[DEBUG] 示例 battle_id={sample_bid}: {hero_type_by_battle[sample_bid]}")


            candidates_by_owner: Dict[str, List[Dict[str, Any]]] = {}
            for raw_row in inferred_rows:
                row = dict(raw_row)
                side = str(row.get("side") or "")
                battle_id = row.get("battle_id")

                candidate = {
                    "battle_id": battle_id,
                    "time": row.get("battle_time"),
                    "time_str": row.get("battle_time_text"),
                    "all_skill_info": row.get("all_skill_info"),
                    f"{side}_team_id": row.get("team_id"),
                    f"{side}_hero1_id": row.get("hero1_id"),
                    f"{side}_hero2_id": row.get("hero2_id"),
                    f"{side}_hero3_id": row.get("hero3_id"),
                    f"{side}_hero1_level": row.get("hero1_level"),
                    f"{side}_hero2_level": row.get("hero2_level"),
                    f"{side}_hero3_level": row.get("hero3_level"),
                    f"{side}_hero1_star": row.get("hero1_star"),
                    f"{side}_hero2_star": row.get("hero2_star"),
                    f"{side}_hero3_star": row.get("hero3_star"),
                    "_side": side,
                    "_hero_type": hero_type_by_battle.get(battle_id, {}).get(side, ""),
                }
                candidates_by_owner.setdefault(
                    str(row.get("player_name") or "").strip(), []
                ).append(candidate)

            for army_id, army in unmatched:
                owner_name = str(army.get("owner_name") or "").strip()
                observed_at = _int(army.get("source_observed_at_ms")) // 1000
                army_hero_type = str(army.get("army_hero_type") or "")
                army_types = _parse_army_hero_types(army_hero_type)

                # 判断实时部队是否有有效的兵种信息
                has_valid_army_types = bool(
                    army_types and len(army_types) == 3 and any(t > 0 for t in army_types)
                )

                candidates = []
                for row in candidates_by_owner.get(owner_name, []):
                    battle_time = _int(row.get("time"))
                    delta = abs(battle_time - observed_at)
                    side = str(row.get("_side") or "")
                    battle_hero_type = row.get("_hero_type", "")

                    # 计算兵种匹配度
                    hero_type_match = 0
                    if has_valid_army_types and battle_hero_type:
                        battle_types = _parse_battle_hero_type(battle_hero_type, side)
                        hero_type_match = _match_hero_types(army_types, battle_types)

                    # 添加调试信息到 lineup 中
                    debug_info = {
                        "has_valid_army_types": has_valid_army_types,
                        "battle_hero_type": battle_hero_type,
                        "hero_type_match": hero_type_match,
                        "army_types": army_types if has_valid_army_types else [],
                    }

                    lineup = self._lineup_from_battle(
                        row, side, "inferred"
                    )
                    if lineup is None:
                        continue

                    # 排序键：(兵种不匹配数, 时间差, -battle_id)
                    # 兵种匹配越多越好，时间差越小越好
                    sort_key = (
                        -(hero_type_match),  # 兵种匹配数（越多越好，所以取负）
                        delta,               # 时间差
                        -_int(row.get("battle_id"))
                    )
                    candidates.append((sort_key, hero_type_match, lineup, delta, has_valid_army_types, battle_hero_type))

                if candidates:
                    candidates.sort()

                    # 排除法：如果有有效兵种信息，检查是否所有候选都匹配度为0
                    first_candidate = candidates[0]
                    if first_candidate[4]:  # has_valid_army_types
                        max_match = max(c[1] for c in candidates)  # 最高匹配度
                        if max_match == 0:
                            # 所有候选都完全不匹配，显示未知
                            result[army_id] = _unknown_lineup()
                            result[army_id]["message"] = "兵种信息完全不匹配，无法推测阵容"
                            continue

                    lineup_candidates = []
                    max_match = max(c[1] for c in candidates)  # 最高匹配度

                    for rank, (sort_key, hero_type_match, lineup, delta, has_valid_army_types, battle_hero_type) in enumerate(candidates, start=1):
                        # 如果存在更高匹配度的候选，跳过当前较低匹配度的候选
                        if hero_type_match < max_match:
                            continue

                        evidence = [
                            f"玩家名一致：{owner_name}",
                            f"战报与观测相差 {delta} 秒",
                            "战报侧三将完整",
                        ]

                        if hero_type_match > 0:
                            evidence.append(f"兵种特性匹配 {hero_type_match}/3")
                            lineup["message"] = f"推测阵容：兵种特性匹配 {hero_type_match}/3"
                            lineup["confidence"] = "high" if hero_type_match >= 2 else "medium"
                        else:
                            lineup["message"] = "推测阵容：同一玩家近期完整战报，非同 ID 精确匹配"
                            lineup["confidence"] = "medium"

                        lineup["evidence"] = evidence
                        lineup["rank"] = rank
                        lineup_candidates.append(lineup)

                    result[army_id] = {
                        **lineup_candidates[0],
                        "lineupCandidates": lineup_candidates,
                    }
            return result

        if "battles_v2" not in self._tables:
            return result
        columns = self._table_columns("battles_v2")
        required = {"battle_id", "time", "atk_team_id", "def_team_id"}
        if not required.issubset(columns):
            return result
        select_columns = self._lineup_select_columns(columns)
        inferred_rows = self.connection.execute(
            f"""
            SELECT {','.join(select_columns)}
            FROM battles_v2
            WHERE COALESCE(time,0) BETWEEN ? AND ?
              AND (atk_name IN ({owner_placeholders})
                   OR def_name IN ({owner_placeholders}))
            ORDER BY COALESCE(time,0) DESC, battle_id DESC
            """,
            [minimum_time, maximum_time] + owner_names + owner_names,
        ).fetchall()
        for army_id, army in unmatched:
            owner_name = str(army.get("owner_name") or "").strip()
            observed_at_seconds = _int(army.get("source_observed_at_ms")) // 1000
            candidates = []
            for raw_row in inferred_rows:
                row = dict(raw_row)
                battle_time = _int(row.get("time"))
                if not battle_time or abs(battle_time - observed_at_seconds) > window_seconds:
                    continue
                for side, name_column in (("atk", "atk_name"), ("def", "def_name")):
                    if str(row.get(name_column) or "").strip() != owner_name:
                        continue
                    lineup = self._lineup_from_battle(row, side, "inferred")
                    if lineup is None or not lineup["complete"]:
                        continue
                    delta = abs(battle_time - observed_at_seconds)
                    candidates.append((delta, -_int(row.get("battle_id")), lineup))

            if candidates:
                candidates.sort()
                lineup_candidates = []
                for rank, (delta, neg_battle_id, lineup) in enumerate(candidates, start=1):
                    lineup["message"] = "推测阵容：同一玩家近期完整战报，非同 ID 精确匹配"
                    lineup["confidence"] = "medium"
                    lineup["evidence"] = [
                        f"玩家名一致：{owner_name}",
                        f"战报与观测相差 {delta} 秒",
                        "战报侧三将完整",
                    ]
                    lineup["rank"] = rank
                    lineup_candidates.append(lineup)

                result[army_id] = {
                    **lineup_candidates[0],
                    "lineupCandidates": lineup_candidates,
                }
        return result

    @staticmethod
    def _lineup_select_columns(columns: set) -> List[str]:
        select_columns = [
            "battle_id",
            "time",
            "time_str" if "time_str" in columns else "'' AS time_str",
            "atk_team_id",
            "def_team_id",
            "atk_name" if "atk_name" in columns else "'' AS atk_name",
            "def_name" if "def_name" in columns else "'' AS def_name",
            "all_skill_info" if "all_skill_info" in columns else "'' AS all_skill_info",
        ]
        for side in ("atk", "def"):
            for position in (1, 2, 3):
                for suffix in ("id", "level", "star"):
                    name = f"{side}_hero{position}_{suffix}"
                    select_columns.append(
                        name if name in columns else f"0 AS {name}"
                    )
        return select_columns

    def _lineup_from_battle(
        self, row: Dict[str, Any], side: str, status: str
    ) -> Optional[Dict[str, Any]]:
        hero_ids = [
            _int(row.get(f"{side}_hero{position}_id"))
            for position in (1, 2, 3)
        ]
        if not any(hero_ids):
            return None
        hero_meta = self._hero_meta
        skill_meta = self._skill_meta
        skills = _parse_skill_info(row.get("all_skill_info"))
        heroes = []
        for position, hero_id in enumerate(hero_ids, start=1):
            if hero_id <= 0:
                continue
            meta = dict(hero_meta.get(hero_id) or {})
            meta.setdefault("id", hero_id)
            meta.setdefault("name", f"武将 {hero_id}")
            meta.setdefault("camp", 0)
            meta.setdefault("army", 0)
            meta.setdefault("quality", 0)
            meta.setdefault("iconId", hero_id)
            meta.setdefault("portraitUrl", UNKNOWN_PORTRAIT)
            meta.setdefault("portraitFallbackUrl", UNKNOWN_PORTRAIT)
            meta.setdefault("portraitLocal", False)
            # 攻守方位置映射：
            # all_skill_info 中：位置 1,2,3 = 攻方，位置 4,5,6 = 守方
            # 攻守方阵型是镜像的，守方需要反转位置
            if side == "atk":
                # 攻方：position 1,2,3 对应 all_skill_info 的 1,2,3
                skill_position = position
            else:
                # 守方：position 1,2,3 对应 all_skill_info 的 6,5,4（镜像反转）
                skill_position = 7 - position
            hero_skills = []
            for skill in skills.get(skill_position, []):
                skill_id = _int(skill.get("skillId"))
                resolved = skill_meta.get(skill_id) or {}
                hero_skills.append(
                    {
                        "id": skill_id,
                        "name": resolved.get("name") or f"战法 {skill_id}",
                        "level": _int(skill.get("level")),
                    }
                )
            heroes.append(
                {
                    **meta,
                    "position": position - 1,
                    "level": _int(row.get(f"{side}_hero{position}_level")),
                    "advance": _int(row.get(f"{side}_hero{position}_star")),
                    "skills": hero_skills,
                }
            )
        complete = len(heroes) == 3
        return {
            "status": status,
            "complete": complete,
            "battleId": _int(row.get("battle_id")),
            "battleTime": _int(row.get("time")),
            "battleTimeText": str(row.get("time_str") or ""),
            "side": side,
            "heroes": heroes,
            "message": (
                "精确阵容" if complete else "精确命中，阵容不完整"
            ) if status == "exact" else "推测阵容",
        }

    def _table_columns(self, table: str) -> set:
        if table not in self._columns:
            self._columns[table] = {
                row[1]
                for row in self.connection.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
        return self._columns[table]


def _unknown_lineup() -> Dict[str, Any]:
    return {
        "status": "unknown",
        "complete": False,
        "battleId": 0,
        "battleTime": 0,
        "battleTimeText": "",
        "side": "",
        "heroes": [],
        "message": "无同 ID 战报，阵容未知",
    }


def _parse_skill_info(raw: Any) -> Dict[int, List[Dict[str, int]]]:
    result: Dict[int, List[Dict[str, int]]] = {}
    for part in str(raw or "").split(";"):
        values = [item.strip() for item in part.split(",")]
        if len(values) < 2 or not values[0].lstrip("-").isdigit():
            continue
        position = int(values[0])
        skills = []
        for index in range(1, len(values), 2):
            skill_id = _int(values[index] if index < len(values) else 0)
            level = _int(
                values[index + 1] if index + 1 < len(values) else 0
            )
            if skill_id > 0:
                skills.append({"skillId": skill_id, "level": level})
        if skills:
            result[position] = skills
    return result


def _bounds_for_armies(armies: Iterable[Dict[str, Any]]) -> Optional[Dict[str, int]]:
    points = []
    for army in armies:
        location = army.get("location") or {}
        for key in ("currentWid", "nextWid", "targetWid"):
            wid = _int(location.get(key))
            if wid > 0:
                points.append(divmod(wid, 10000))
    if not points:
        return None
    rows = [point[0] for point in points]
    cols = [point[1] for point in points]
    return {
        "rowUp": max(0, min(rows) - 4),
        "rowDown": max(rows) + 4,
        "colLeft": max(0, min(cols) - 4),
        "colRight": max(cols) + 4,
    }


def _offline_source_label(cmd_id: int) -> str:
    if cmd_id == 5028:
        return "5028 增量"
    if cmd_id == 5026:
        return "5026 基线清理"
    return f"cmd {cmd_id}" if cmd_id else "来源未知"


def _parse_army_hero_types(army_hero_type: str) -> List[int]:
    """
    解析实时部队的兵种信息
    输入格式: "2,12;2,32;2,172;"
    返回: [12, 32, 172] - 每个英雄的兵种特性
    """
    result = []
    for part in str(army_hero_type or "").split(";"):
        values = part.split(",")
        if len(values) >= 2:
            try:
                # 取第二个数字作为兵种特性
                result.append(int(values[1]))
            except (ValueError, IndexError):
                pass
    return result


def _parse_battle_hero_type(hero_type: str, side: str) -> List[int]:
    """
    解析战报中的兵种信息
    输入格式: "0,23,23,31," 或 "12,21,32,0,"
    攻方：取后3个有效数字
    守方：取前3个有效数字（反转以匹配镜像）
    返回: [23, 23, 31] 或 [32, 21, 12]（守方反转）
    """
    values = [v.strip() for v in str(hero_type or "").split(",") if v.strip()]

    if len(values) < 3:
        return []

    if side == "atk":
        # 攻方：取后3个数字
        result = values[-3:]
    else:
        # 守方：取前3个数字，然后反转（镜像）
        result = values[:3]
        result = result[::-1]  # 反转列表

    return [int(v) for v in result if v.isdigit()]


def _match_hero_types(army_types: List[int], battle_types: List[int]) -> int:
    """
    计算兵种特性的匹配度
    返回匹配的数量 (0-3)
    """
    if len(army_types) != 3 or len(battle_types) != 3:
        return 0

    match_count = 0
    for a_type, b_type in zip(army_types, battle_types):
        if a_type == b_type and a_type > 0:
            match_count += 1

    return match_count


def _table_names(connection: sqlite3.Connection) -> set:
    try:
        return {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    except sqlite3.Error:
        return set()


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return default


def _age_ms(observed_at_ms: int, now_ms: int) -> int:
    observed_at_ms = _int(observed_at_ms)
    if observed_at_ms <= 0:
        return 0
    return max(0, _int(now_ms) - observed_at_ms)
