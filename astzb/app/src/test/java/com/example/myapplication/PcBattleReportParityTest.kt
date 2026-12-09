package com.example.myapplication

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.io.File

class PcBattleReportParityTest {
    private fun packet(id: Int, payload: String) = LocalStzbPacket(id.toString(), 3, "zlib", "fixture", "", payload, "")
    private val contract get() = JSONObject(File("../../protocol/contracts/battle-report-pc-parity.json").readText())

    @Test fun sameDecodedPacketsMatchPcFieldsAndHeroes() {
        val cases = contract.getJSONArray("cases")
        for (index in 0 until cases.length()) {
            val fixture = cases.getJSONObject(index)
            val parsed = LocalFullBattleParser.parse(packet(fixture.getInt("command"), fixture.getJSONArray("payload").toString()))
            assertEquals(fixture.getString("name"), 1, parsed.size)
            val battle = parsed.single()
            val expected = fixture.getJSONObject("expected")
            // 仅在测试中反射数据类字段，以同一份跨语言契约逐字段对照。
            expected.keys().forEach { name ->
                if (name.endsWith("Heroes")) {
                    val actual = if (name == "attackerHeroes") battle.attackerHeroes else battle.defenderHeroes
                    val expectedHeroes = expected.getJSONArray(name)
                    assertEquals(expectedHeroes.length(), actual.size)
                    actual.forEachIndexed { pos, hero ->
                        val expectedHero = expectedHeroes.getJSONObject(pos)
                        expectedHero.keys().forEach { field ->
                            val javaField = LocalBattleHero::class.java.getDeclaredField(field).apply { isAccessible = true }
                            assertEquals("$name[$pos].$field", expectedHero.getLong(field), (javaField.get(hero) as Number).toLong())
                        }
                    }
                } else {
                    val javaField = LocalFullBattle::class.java.getDeclaredField(name).apply { isAccessible = true }
                    val actual = javaField.get(battle)
                    if (actual is Number) assertEquals(name, expected.getLong(name), actual.toLong())
                    else assertEquals(name, expected.getString(name), actual)
                }
            }
        }
    }

    private fun first(): LocalFullBattle {
        val fixture = contract.getJSONArray("cases").getJSONObject(0)
        return LocalFullBattleParser.parse(packet(10, fixture.getJSONArray("payload").toString())).single()
    }

    @Test fun sparseRepeatCannotEraseCompleteReport() {
        val full = first()
        val sparse = full.copy(attackerName = "", attackerTeamId = 0, attackAllHeroInfo = "",
            attackerHeroes = emptyList(), allSkillInfo = "", rawJson = "{\"attack_name\":\"\",\"attack_hp\":0}")
        val merged = BattleReportMerge.merge(full, sparse)
        assertEquals(full.attackerName, merged.attackerName)
        assertEquals(full.attackerTeamId, merged.attackerTeamId)
        assertEquals(full.attackerHeroes, merged.attackerHeroes)
        assertEquals(full.allSkillInfo, merged.allSkillInfo)
        assertEquals(full.attackerName, JSONObject(merged.rawJson).getString("attack_name"))
    }

    @Test fun detailedRepeatFillsMissingValuesAndMoreCompleteHeroes() {
        val full = first()
        val sparse = full.copy(attackerName = "", attackerTeamId = 0, attackerHeroes = full.attackerHeroes.take(1),
            attackAllHeroInfo = "", allSkillInfo = "", rawJson = "{\"attack_name\":\"\"}")
        val merged = BattleReportMerge.merge(sparse, full)
        assertEquals(full.attackerName, merged.attackerName)
        assertEquals(full.attackerTeamId, merged.attackerTeamId)
        assertEquals(3, merged.attackerHeroes.size)
        assertEquals(full.allSkillInfo, merged.allSkillInfo)
        assertEquals(merged, BattleReportMerge.merge(merged, full))
    }

    @Test fun equalCompletenessDoesNotRewriteFirstObservedHeroes() {
        val full = first()
        val changed = full.copy(attackerHeroes = full.attackerHeroes.map { it.copy(level = 1) })
        assertEquals(full.attackerHeroes, BattleReportMerge.merge(full, changed).attackerHeroes)
    }
}
