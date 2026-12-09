package com.local.stzb

import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PersonalStartupInitializerTest {
    @Test
    fun `concurrent activity entry initializes only once`() = runTest {
        var calls = 0
        val initializer = PersonalStartupInitializer { calls++ }
        val first = async { initializer.ensureInitialized() }
        val second = async { initializer.ensureInitialized() }
        first.await()
        second.await()
        initializer.ensureInitialized()
        assertEquals(1, calls)
    }

    @Test
    fun `failed startup can be retried`() = runTest {
        var calls = 0
        val initializer = PersonalStartupInitializer {
            calls++
            if (calls == 1) error("fixture failed")
        }
        assertTrue(runCatching { initializer.ensureInitialized() }.isFailure)
        initializer.ensureInitialized()
        initializer.ensureInitialized()
        assertEquals(2, calls)
    }
}
