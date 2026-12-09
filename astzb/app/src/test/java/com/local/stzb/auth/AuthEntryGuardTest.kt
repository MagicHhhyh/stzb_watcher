package com.local.stzb.auth

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthEntryGuardTest {
    @Test
    fun `personal build can enter without a remote session`() {
        assertTrue(AuthEntryPolicy.canEnter(isGranted = false, personalUse = true))
        assertFalse(AuthEntryPolicy.canEnter(isGranted = false, personalUse = false))
    }
    @Test
    fun `entry is denied until process access has been granted`() {
        assertFalse(AuthEntryPolicy.canEnter(isGranted = false))
        assertTrue(AuthEntryPolicy.canEnter(isGranted = true))
    }
}
