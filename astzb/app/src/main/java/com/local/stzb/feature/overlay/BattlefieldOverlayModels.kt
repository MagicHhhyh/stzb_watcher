package com.local.stzb.feature.overlay

import com.local.stzb.domain.battlefield.ArrivalWindow

data class OverlayHero(val name: String, val advance: Int, val skills: List<String> = emptyList(), val position: String = "")

data class OverlayTeam(
    val teamId: Int,
    val playerName: String,
    val stateText: String,
    val heroes: List<OverlayHero>,
    val destination: String,
    val arrivalAt: Long?,
    val updatedAt: Long,
    val winRate: Double?,
    val unionName: String = "",
    val identity: String = "",
)

data class OverlayFilters(val player: String = "", val hero: String = "", val union: String = "", val armyState: String = "", val arrival: ArrivalWindow = ArrivalWindow())

fun filterOverlayTeams(teams: List<OverlayTeam>, filter: OverlayFilters, nowSeconds: Long = System.currentTimeMillis() / 1000): List<OverlayTeam> = teams.filter { team ->
    (filter.player.isBlank() || team.playerName.contains(filter.player.trim(), ignoreCase = true)) &&
    (filter.hero.isBlank() || team.heroes.any { hero ->
        hero.name.contains(filter.hero.trim(), ignoreCase = true) || hero.skills.any { it.contains(filter.hero.trim(), ignoreCase = true) }
    }) && (filter.union.isBlank() || team.unionName == filter.union) &&
    (filter.armyState.isBlank() || team.stateText == filter.armyState) && filter.arrival.matches(team.arrivalAt, nowSeconds)
}

data class OverlayMonitorState(
    val teams: List<OverlayTeam> = emptyList(),
    val captureRunning: Boolean = false,
    val error: String? = null,
)
