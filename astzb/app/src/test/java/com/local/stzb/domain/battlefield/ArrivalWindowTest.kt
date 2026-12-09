package com.local.stzb.domain.battlefield

import org.junit.Assert.*
import org.junit.Test

class ArrivalWindowTest {
    @Test fun includesBothBoundariesAndMovesWithTheClock() {
        val range = ArrivalWindow(30, 120)
        assertTrue(range.matches(1030, 1000))
        assertTrue(range.matches(1120, 1000))
        assertFalse(range.matches(1029, 1000))
        assertFalse(range.matches(1121, 1000))
        assertFalse(range.matches(1030, 1001))
        assertTrue(range.matches(1121, 1001))
    }
    @Test fun openBoundsUnknownExpiredAndInvalidRanges() {
        assertTrue(ArrivalWindow().matches(null, 1000))
        assertTrue(ArrivalWindow(maxSeconds = 60).matches(1000, 1000))
        assertFalse(ArrivalWindow(maxSeconds = 60).matches(999, 1000))
        assertFalse(ArrivalWindow(0, 60).matches(null, 1000))
        assertFalse(ArrivalWindow(0, 60).matches(0, 1000))
        assertTrue(ArrivalWindow(minSeconds = 60).matches(5000, 1000))
        assertTrue(runCatching { ArrivalWindow(120, 30) }.isFailure)
        assertTrue(runCatching { ArrivalWindow(-1, 30) }.isFailure)
    }
}
