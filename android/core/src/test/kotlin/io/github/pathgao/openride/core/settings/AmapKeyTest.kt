package io.github.pathgao.openride.core.settings

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AmapKeyTest {
    private val valid = "0123456789abcdef".repeat(2)

    @Test
    fun acceptsThirtyTwoHexDigits() {
        assertTrue(AmapKey.isWellFormed(valid))
        assertTrue(AmapKey.isWellFormed(valid.uppercase()))
        assertTrue(AmapKey.isWellFormed("  $valid\n"))
    }

    @Test
    fun rejectsWrongLengthOrCharacters() {
        assertFalse(AmapKey.isWellFormed(""))
        assertFalse(AmapKey.isWellFormed(valid.dropLast(1)))
        assertFalse(AmapKey.isWellFormed(valid + "0"))
        assertFalse(AmapKey.isWellFormed(valid.dropLast(1) + "g"))
    }

    @Test
    fun maskKeepsOnlyTheEnds() {
        val masked = AmapKey.masked(valid)
        assertEquals(16, masked.length)
        assertTrue(masked.startsWith("0123"))
        assertTrue(masked.endsWith("cdef"))
        assertFalse(masked.contains(valid.drop(4).dropLast(4)))
        assertEquals("", AmapKey.masked("  "))
        assertEquals("••••", AmapKey.masked("1234"))
    }
}
