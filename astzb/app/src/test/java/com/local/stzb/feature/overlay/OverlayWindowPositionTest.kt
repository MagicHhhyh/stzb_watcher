package com.local.stzb.feature.overlay

import org.junit.Assert.assertEquals
import org.junit.Test

class OverlayWindowPositionTest {
    @Test fun resizeClampsToUsableMinimumAndScreenIncludingRotation() {
        assertEquals(OverlayPanelSize(260f, 300f), clampOverlayPanel(OverlayPanelSize(100f, 100f), 390f, 844f))
        assertEquals(OverlayPanelSize(374f, 812f), clampOverlayPanel(OverlayPanelSize(1000f, 1000f), 390f, 844f))
        assertEquals(OverlayPanelSize(500f, 328f), clampOverlayPanel(OverlayPanelSize(500f, 600f), 844f, 360f))
        assertEquals(OverlayPanelSize(184f, 168f), clampOverlayPanel(OverlayPanelSize(292f, 340f), 200f, 200f))
    }
    @Test fun clampsExpandedAndCollapsedWindowsInsideScreen() {
        assertEquals(OverlayPosition(0, 0), clampOverlayPosition(-20, -30, OverlaySize(370, 600), OverlaySize(1080, 2400)))
        assertEquals(OverlayPosition(710, 1800), clampOverlayPosition(900, 2200, OverlaySize(370, 600), OverlaySize(1080, 2400)))
        assertEquals(OverlayPosition(1008, 2328), clampOverlayPosition(1200, 2500, OverlaySize(72, 72), OverlaySize(1080, 2400)))
    }
}
