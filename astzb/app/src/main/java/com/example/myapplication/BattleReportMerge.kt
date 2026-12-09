package com.example.myapplication

import org.json.JSONObject

/** PC 合并口径：首次值优先，后续只补空值；更完整的武将列表才替换旧列表。 */
object BattleReportMerge {
    fun merge(existing: LocalFullBattle?, incoming: LocalFullBattle): LocalFullBattle {
        if (existing == null) return incoming
        require(existing.battleId == incoming.battleId) { "不能合并不同战报" }
        return existing.copy(
            time = if (existing.time == 0L) incoming.time else existing.time,
            result = if (existing.result == 0) incoming.result else existing.result,
            fightType = if (existing.fightType == 0) incoming.fightType else existing.fightType,
            wid = if (existing.wid == 0) incoming.wid else existing.wid,
            widName = existing.widName.ifBlank { incoming.widName },
            widCode = existing.widCode.ifBlank { incoming.widCode },
            attackerName = existing.attackerName.ifBlank { incoming.attackerName },
            attackerUid = existing.attackerUid.ifBlank { incoming.attackerUid },
            attackerUnion = existing.attackerUnion.ifBlank { incoming.attackerUnion },
            attackerUnionId = if (existing.attackerUnionId == 0) incoming.attackerUnionId else existing.attackerUnionId,
            attackerPower = if (existing.attackerPower == 0) incoming.attackerPower else existing.attackerPower,
            attackerGongxun = if (existing.attackerGongxun == 0) incoming.attackerGongxun else existing.attackerGongxun,
            attackerHp = if (existing.attackerHp == 0) incoming.attackerHp else existing.attackerHp,
            defenderName = existing.defenderName.ifBlank { incoming.defenderName },
            defenderUid = existing.defenderUid.ifBlank { incoming.defenderUid },
            defenderUnion = existing.defenderUnion.ifBlank { incoming.defenderUnion },
            defenderUnionId = if (existing.defenderUnionId == 0) incoming.defenderUnionId else existing.defenderUnionId,
            defenderLevel = if (existing.defenderLevel == 0) incoming.defenderLevel else existing.defenderLevel,
            defenderPower = if (existing.defenderPower == 0) incoming.defenderPower else existing.defenderPower,
            defenderGongxun = if (existing.defenderGongxun == 0) incoming.defenderGongxun else existing.defenderGongxun,
            defenderHp = if (existing.defenderHp == 0) incoming.defenderHp else existing.defenderHp,
            weather = if (existing.weather == 0) incoming.weather else existing.weather,
            inNight = if (existing.inNight == 0) incoming.inNight else existing.inNight,
            isNpc = if (existing.isNpc == 0) incoming.isNpc else existing.isNpc,
            isAi = if (existing.isAi == 0) incoming.isAi else existing.isAi,
            blockId = if (existing.blockId == 0) incoming.blockId else existing.blockId,
            cityType = if (existing.cityType == 0) incoming.cityType else existing.cityType,
            borrowLand = if (existing.borrowLand == 0) incoming.borrowLand else existing.borrowLand,
            garrison = if (existing.garrison == 0) incoming.garrison else existing.garrison,
            firstOccupyLvnLand = if (existing.firstOccupyLvnLand == 0) incoming.firstOccupyLvnLand else existing.firstOccupyLvnLand,
            attackerTeamId = if (existing.attackerTeamId == 0) incoming.attackerTeamId else existing.attackerTeamId,
            defenderTeamId = if (existing.defenderTeamId == 0) incoming.defenderTeamId else existing.defenderTeamId,
            attackerAdvance = existing.attackerAdvance.ifBlank { incoming.attackerAdvance },
            defenderAdvance = existing.defenderAdvance.ifBlank { incoming.defenderAdvance },
            attackerHeroType = existing.attackerHeroType.ifBlank { incoming.attackerHeroType },
            defenderHeroType = existing.defenderHeroType.ifBlank { incoming.defenderHeroType },
            attackerGearInfo = existing.attackerGearInfo.ifBlank { incoming.attackerGearInfo },
            defenderGearInfo = existing.defenderGearInfo.ifBlank { incoming.defenderGearInfo },
            allSkillInfo = existing.allSkillInfo.ifBlank { incoming.allSkillInfo },
            attackAllHeroInfo = existing.attackAllHeroInfo.ifBlank { incoming.attackAllHeroInfo },
            defendAllHeroInfo = existing.defendAllHeroInfo.ifBlank { incoming.defendAllHeroInfo },
            attackAllSubHeroInfo = existing.attackAllSubHeroInfo.ifBlank { incoming.attackAllSubHeroInfo },
            defendAllSubHeroInfo = existing.defendAllSubHeroInfo.ifBlank { incoming.defendAllSubHeroInfo },
            attackSupportUserInfo = existing.attackSupportUserInfo.ifBlank { incoming.attackSupportUserInfo },
            defendSupportUserInfo = existing.defendSupportUserInfo.ifBlank { incoming.defendSupportUserInfo },
            sourceMsgId = existing.sourceMsgId.ifBlank { incoming.sourceMsgId },
            rawJson = mergeRaw(existing.rawJson, incoming.rawJson),
            attackerHeroes = if (incoming.attackerHeroes.size > existing.attackerHeroes.size) incoming.attackerHeroes else existing.attackerHeroes,
            defenderHeroes = if (incoming.defenderHeroes.size > existing.defenderHeroes.size) incoming.defenderHeroes else existing.defenderHeroes,
        )
    }

    private fun mergeRaw(old: String, new: String): String {
        val existing = runCatching { JSONObject(old) }.getOrElse { return new }
        val incoming = runCatching { JSONObject(new) }.getOrElse { return old }
        incoming.keys().forEach { key ->
            val before = existing.opt(key)
            val empty = before == null || before == JSONObject.NULL ||
                (before is String && before.isBlank()) || (before is Number && before.toDouble() == 0.0)
            val value = incoming.opt(key)
            if (empty && value != null && value != JSONObject.NULL && value.toString().isNotBlank()) {
                existing.put(key, value)
            }
        }
        return existing.toString()
    }
}
