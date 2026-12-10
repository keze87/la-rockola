package ar.carpincho.rockola

import android.app.Notification
import android.content.Context
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import androidx.core.app.NotificationManagerCompat

internal enum class NotificationAlertType {
    WHATSAPP,
    MISSED_CALL,
}

/**
 * Reglas puras para clasificar notificaciones entrantes sin romper la cuarta pared
 * ni anunciar llamadas en curso o resúmenes de grupo.
 */
internal object NotificationAlertPolicy {
    private val WHATSAPP_PACKAGES = setOf("com.whatsapp", "com.whatsapp.w4b")

    fun classifyNotification(
        packageName: String?,
        category: String?,
        isOngoing: Boolean,
        isGroupSummary: Boolean,
    ): NotificationAlertType? {
        if (isOngoing || isGroupSummary) return null
        if (category == Notification.CATEGORY_CALL) return null
        if (category == Notification.CATEGORY_MISSED_CALL) {
            return NotificationAlertType.MISSED_CALL
        }
        if (packageName != null && packageName in WHATSAPP_PACKAGES) {
            if (category == Notification.CATEGORY_MESSAGE || category == null) {
                return NotificationAlertType.WHATSAPP
            }
        }
        return null
    }

    fun resolveEffectiveEnabled(requestedEnabled: Boolean, permissionGranted: Boolean): Boolean {
        return requestedEnabled && permissionGranted
    }
}

/**
 * Mantiene en memoria las notificaciones sin leer / llamadas perdidas pendientes
 * hasta que el locutor las anuncia al aire o el usuario las descarta/lee antes.
 */
internal class PendingNotificationTracker {
    private var enabled: Boolean = false
    private val whatsappKeys = LinkedHashSet<String>()
    private val missedCallKeys = LinkedHashSet<String>()

    @Synchronized
    fun setEnabled(value: Boolean) {
        enabled = value
        if (!value) {
            whatsappKeys.clear()
            missedCallKeys.clear()
        }
    }

    @Synchronized
    fun isEnabled(): Boolean = enabled

    @Synchronized
    fun onNotificationPosted(key: String, type: NotificationAlertType) {
        if (!enabled || key.isBlank()) return
        when (type) {
            NotificationAlertType.WHATSAPP -> whatsappKeys.add(key)
            NotificationAlertType.MISSED_CALL -> missedCallKeys.add(key)
        }
    }

    @Synchronized
    fun onNotificationRemoved(key: String) {
        if (key.isBlank()) return
        whatsappKeys.remove(key)
        missedCallKeys.remove(key)
    }

    @Synchronized
    fun consumePendingAlertType(): String? {
        if (!enabled) return null
        val hasWa = whatsappKeys.isNotEmpty()
        val hasMc = missedCallKeys.isNotEmpty()
        whatsappKeys.clear()
        missedCallKeys.clear()
        return when {
            hasWa && hasMc -> "both"
            hasWa -> "whatsapp"
            hasMc -> "missed_call"
            else -> null
        }
    }
}

/**
 * Escucha notificaciones de WhatsApp sin leer y llamadas perdidas cuando el usuario
 * habilita explícitamente los avisos telefónicos en modo host.
 */
class RockolaNotificationListener : NotificationListenerService() {

    companion object {
        const val KEY_RADIO_PHONE_ALERTS_ENABLED = "radio_phone_alerts_enabled"
        private val tracker = PendingNotificationTracker()

        @JvmStatic
        fun isFeatureEnabled(context: Context): Boolean {
            val prefs = context.getSharedPreferences(RockolaForegroundService.PREFS_NAME, Context.MODE_PRIVATE)
            return prefs.getBoolean(KEY_RADIO_PHONE_ALERTS_ENABLED, false)
        }

        @JvmStatic
        fun setFeatureEnabled(context: Context, enabled: Boolean) {
            val prefs = context.getSharedPreferences(RockolaForegroundService.PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putBoolean(KEY_RADIO_PHONE_ALERTS_ENABLED, enabled).apply()
            tracker.setEnabled(enabled)
        }

        @JvmStatic
        fun hasListenerPermission(context: Context): Boolean {
            return NotificationManagerCompat.getEnabledListenerPackages(context).contains(context.packageName)
        }

        @JvmStatic
        fun consumePendingAlertType(): String? = tracker.consumePendingAlertType()
    }

    override fun onCreate() {
        super.onCreate()
        tracker.setEnabled(isFeatureEnabled(this))
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        tracker.setEnabled(isFeatureEnabled(this))
    }

    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        if (sbn == null) return
        val enabled = isFeatureEnabled(this)
        if (!enabled) {
            tracker.setEnabled(false)
            return
        }
        tracker.setEnabled(true)
        val notification = sbn.notification ?: return
        val isOngoing = (notification.flags and Notification.FLAG_ONGOING_EVENT) != 0
        val isGroupSummary = (notification.flags and Notification.FLAG_GROUP_SUMMARY) != 0
        val alertType = NotificationAlertPolicy.classifyNotification(
            packageName = sbn.packageName,
            category = notification.category,
            isOngoing = isOngoing,
            isGroupSummary = isGroupSummary,
        ) ?: return
        val key = sbn.key ?: return
        tracker.onNotificationPosted(key, alertType)
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification?) {
        val key = sbn?.key ?: return
        tracker.onNotificationRemoved(key)
    }
}
