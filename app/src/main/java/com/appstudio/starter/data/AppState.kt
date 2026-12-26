package com.appstudio.starter.data

import androidx.compose.runtime.Immutable

@Immutable
data class AppCardItem(
    val id: Int,
    val title: String,
    val subtitle: String,
    val value: String,
    val badge: String
)

object AppRepository {
    val appTitle: String = "AppStudioStarter"
    val appTagline: String = "Smart daily budget & expense control"
    val heroStatLabel: String = "Spent This Month"
    val heroStatValue: String = "₹14,250"
    val navTabs: List<String> = listOf("Home", "Charts", "Budget", "Settings")

    val initialItems: List<AppCardItem> = listOf(
        AppCardItem(1, "Groceries & Market", "Today • UPI", "-₹840", "Food"),
        AppCardItem(2, "Metro & Commute", "Yesterday • Card", "-₹320", "Travel"),
        AppCardItem(3, "Freelance Payout", "Dec 24 • Bank", "+₹12,000", "Income"),
        AppCardItem(4, "Electricity Bill", "Dec 22 • Auto-Pay", "-₹1,450", "Bills")
    )
}
