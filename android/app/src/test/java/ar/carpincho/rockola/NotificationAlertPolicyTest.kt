package ar.carpincho.rockola

import android.app.Notification
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationAlertPolicyTest {

    @Test
    fun `clasifica mensajes de WhatsApp y WhatsApp Business cuando no son resumen ni continuos`() {
        assertEquals(
            NotificationAlertType.WHATSAPP,
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp",
                category = Notification.CATEGORY_MESSAGE,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
        assertEquals(
            NotificationAlertType.WHATSAPP,
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp.w4b",
                category = null,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
    }

    @Test
    fun `ignora resúmenes de grupo, notificaciones continuas y llamadas en curso`() {
        assertNull(
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp",
                category = Notification.CATEGORY_MESSAGE,
                isOngoing = false,
                isGroupSummary = true,
            ),
        )
        assertNull(
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp",
                category = Notification.CATEGORY_SERVICE,
                isOngoing = true,
                isGroupSummary = false,
            ),
        )
        assertNull(
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp",
                category = Notification.CATEGORY_CALL,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
        assertNull(
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.google.android.dialer",
                category = Notification.CATEGORY_CALL,
                isOngoing = true,
                isGroupSummary = false,
            ),
        )
    }

    @Test
    fun `clasifica llamadas perdidas de marcador o WhatsApp`() {
        assertEquals(
            NotificationAlertType.MISSED_CALL,
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.google.android.dialer",
                category = Notification.CATEGORY_MISSED_CALL,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
        assertEquals(
            NotificationAlertType.MISSED_CALL,
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.whatsapp",
                category = Notification.CATEGORY_MISSED_CALL,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
    }

    @Test
    fun `ignora paquetes ajenos que no son llamadas perdidas`() {
        assertNull(
            NotificationAlertPolicy.classifyNotification(
                packageName = "com.instagram.android",
                category = Notification.CATEGORY_MESSAGE,
                isOngoing = false,
                isGroupSummary = false,
            ),
        )
    }

    @Test
    fun `tracker elimina avisos leidos o descartados antes de anunciar y combina ambos tipos`() {
        val tracker = PendingNotificationTracker()
        tracker.setEnabled(true)

        tracker.onNotificationPosted("wa-1", NotificationAlertType.WHATSAPP)
        tracker.onNotificationRemoved("wa-1")
        assertNull(tracker.consumePendingAlertType())

        tracker.onNotificationPosted("wa-2", NotificationAlertType.WHATSAPP)
        assertEquals("whatsapp", tracker.consumePendingAlertType())
        assertNull(tracker.consumePendingAlertType())

        tracker.onNotificationPosted("mc-1", NotificationAlertType.MISSED_CALL)
        assertEquals("missed_call", tracker.consumePendingAlertType())

        tracker.onNotificationPosted("wa-3", NotificationAlertType.WHATSAPP)
        tracker.onNotificationPosted("mc-2", NotificationAlertType.MISSED_CALL)
        assertEquals("both", tracker.consumePendingAlertType())
        assertNull(tracker.consumePendingAlertType())

        tracker.onNotificationPosted("wa-4", NotificationAlertType.WHATSAPP)
        tracker.setEnabled(false)
        assertNull(tracker.consumePendingAlertType())
    }

    @Test
    fun `no habilita avisos telefonicos si falta el permiso de notificaciones`() {
        assertFalse(NotificationAlertPolicy.resolveEffectiveEnabled(requestedEnabled = true, permissionGranted = false))
        assertFalse(NotificationAlertPolicy.resolveEffectiveEnabled(requestedEnabled = false, permissionGranted = true))
        assertFalse(NotificationAlertPolicy.resolveEffectiveEnabled(requestedEnabled = false, permissionGranted = false))
        assertTrue(NotificationAlertPolicy.resolveEffectiveEnabled(requestedEnabled = true, permissionGranted = true))
    }
}
