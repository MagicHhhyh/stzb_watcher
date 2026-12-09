package com.local.stzb.auth

object AuthEntryPolicy {
    fun canEnter(isGranted: Boolean, personalUse: Boolean = false): Boolean = personalUse || isGranted
}
