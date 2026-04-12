package com.zeelin.xianyu.util

import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale
import java.util.TimeZone

private val timestampRegex = Regex(
    """^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.(\d+))?(Z|[+-]\d{2}:\d{2})?$""",
)

private fun parseServerTimestamp(raw: String?): Date? {
    val source = raw?.trim().orEmpty()
    if (source.isBlank()) return null

    val match = timestampRegex.matchEntire(source) ?: return null
    val base = match.groupValues[1]
    val fraction = match.groupValues[3]
    val zone = match.groupValues[4]
    val millis = when {
        fraction.isBlank() -> "000"
        fraction.length >= 3 -> fraction.take(3)
        else -> fraction.padEnd(3, '0')
    }
    val normalized = buildString {
        append(base)
        append('.')
        append(millis)
        append(zone)
    }

    val formatter = if (zone.isBlank()) {
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS", Locale.getDefault()).apply {
            timeZone = TimeZone.getDefault()
        }
    } else {
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSXXX", Locale.getDefault())
    }
    return runCatching { formatter.parse(normalized) }.getOrNull()
}

fun formatServerTimestamp(raw: String?, includeYearWhenNeeded: Boolean = true): String {
    val date = parseServerTimestamp(raw) ?: return "--:--"
    val now = Calendar.getInstance()
    val target = Calendar.getInstance().apply { time = date }

    val sameYear = now.get(Calendar.YEAR) == target.get(Calendar.YEAR)
    val sameDay = sameYear && now.get(Calendar.DAY_OF_YEAR) == target.get(Calendar.DAY_OF_YEAR)
    val pattern = when {
        sameDay -> "HH:mm"
        sameYear -> "MM-dd HH:mm"
        includeYearWhenNeeded -> "yyyy-MM-dd HH:mm"
        else -> "MM-dd HH:mm"
    }
    return SimpleDateFormat(pattern, Locale.getDefault()).format(date)
}
