package ar.carpincho.rockola

import com.getcapacitor.JSObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RockolaServerPluginPolicyTest {
    @Test
    fun `VolumeChangeTracker solo notifica cuando cambia nivel o estado de mute`() {
        val tracker = VolumeChangeTracker()

        // Primer seed inicializa sin disparar cambio espurio en rechequeos iguales
        tracker.seed(level = 60, muted = false)
        assertFalse(tracker.updateIfChanged(level = 60, muted = false))
        assertFalse(tracker.updateIfChanged(level = 60, muted = false))

        // Cambio en el nivel dispara notificación una sola vez
        assertTrue(tracker.updateIfChanged(level = 65, muted = false))
        assertFalse(tracker.updateIfChanged(level = 65, muted = false))

        // Cambio en mute con mismo nivel también dispara notificación
        assertTrue(tracker.updateIfChanged(level = 65, muted = true))
        assertFalse(tracker.updateIfChanged(level = 65, muted = true))

        // Si se consulta sin seed previo, el primer updateIfChanged sí registra el estado inicial
        val unseeded = VolumeChangeTracker()
        assertTrue(unseeded.updateIfChanged(level = 40, muted = false))
        assertFalse(unseeded.updateIfChanged(level = 40, muted = false))
    }

    @Test
    fun `NativeEventBuffer clasifica eventos de estado vs eventos buffereados y drena en orden FIFO acotado`() {
        assertTrue(NativeEventBuffer.isBufferedEvent("nativeCommandError"))
        assertTrue(NativeEventBuffer.isBufferedEvent("shortcutAction"))
        assertFalse(NativeEventBuffer.isBufferedEvent("mediaVolumeChanged"))
        assertFalse(NativeEventBuffer.isBufferedEvent("pipModeChanged"))
        assertFalse(NativeEventBuffer.isBufferedEvent("imeInsetsChanged"))
        assertFalse(NativeEventBuffer.isBufferedEvent("backProgress"))

        val buffer = NativeEventBuffer(maxPerEvent = 2)
        // Eventos de estado no se bufferean
        assertFalse(buffer.enqueue("mediaVolumeChanged", JSObject().put("level", 50)))

        // Eventos de error/acción se bufferean con tope descartando los más viejos
        assertTrue(buffer.enqueue("nativeCommandError", JSObject().put("cmd", "play").put("seq", 1)))
        assertTrue(buffer.enqueue("nativeCommandError", JSObject().put("cmd", "skip").put("seq", 2)))
        assertTrue(buffer.enqueue("nativeCommandError", JSObject().put("cmd", "prev").put("seq", 3)))

        val drained = buffer.drain("nativeCommandError")
        assertEquals(2, drained.size)
        assertEquals("skip", drained[0].getString("cmd"))
        assertEquals("prev", drained[1].getString("cmd"))

        // Segundo drain queda vacío
        assertTrue(buffer.drain("nativeCommandError").isEmpty())
    }

    @Test
    fun `ServerStartPolicy evita reiniciar servicio en segundo plano y bloquea fallback FGS sin UI visible`() {
        // Si ya está corriendo con el mismo puerto y sin cambio de carpeta, no debe relanzar el servicio
        assertFalse(
            ServerStartPolicy.shouldStartService(
                isRunning = true,
                hasActiveWorker = true,
                requestedPort = 17290,
                currentPort = 17290,
                requestedMusicDir = null,
                currentMusicDir = "content://music",
            ),
        )
        assertFalse(
            ServerStartPolicy.shouldStartService(
                isRunning = true,
                hasActiveWorker = true,
                requestedPort = 17290,
                currentPort = 17290,
                requestedMusicDir = "content://music",
                currentMusicDir = "content://music",
            ),
        )
        // Si cambió el puerto o la carpeta, o no está corriendo, sí debe iniciar el servicio
        assertTrue(
            ServerStartPolicy.shouldStartService(
                isRunning = true,
                hasActiveWorker = true,
                requestedPort = 17291,
                currentPort = 17290,
                requestedMusicDir = null,
                currentMusicDir = "content://music",
            ),
        )
        assertTrue(
            ServerStartPolicy.shouldStartService(
                isRunning = false,
                hasActiveWorker = false,
                requestedPort = 17290,
                currentPort = 17290,
                requestedMusicDir = null,
                currentMusicDir = null,
            ),
        )

        // Nunca hacer fallback a startForegroundService() si la UI no está visible
        assertTrue(ServerStartPolicy.canFallbackToForegroundStart(isUiVisible = true))
        assertFalse(ServerStartPolicy.canFallbackToForegroundStart(isUiVisible = false))
    }

    @Test
    fun `LocationResolutionPolicy elige ubicacion fresca mas reciente y descarta obsoletas`() {
        val nowMs = 1_000_000L
        val candidates = listOf(
            LocationSample(latitude = -31.4, longitude = -64.1, elapsedRealtimeMs = nowMs - 600_000L, accuracyMeters = 10f),
            LocationSample(latitude = -34.6, longitude = -58.3, elapsedRealtimeMs = nowMs - 15_000L, accuracyMeters = 25f),
            LocationSample(latitude = -32.9, longitude = -60.6, elapsedRealtimeMs = nowMs - 45_000L, accuracyMeters = 12f),
        )

        val picked = LocationResolutionPolicy.selectFreshLocation(
            samples = candidates,
            nowElapsedMs = nowMs,
            maxAgeMs = 120_000L,
        )
        assertEquals(-34.6, picked!!.latitude, 0.0001)
        assertEquals(-58.3, picked.longitude, 0.0001)

        val staleOnly = listOf(
            LocationSample(latitude = -31.4, longitude = -64.1, elapsedRealtimeMs = nowMs - 300_000L, accuracyMeters = 10f),
        )
        assertNull(
            LocationResolutionPolicy.selectFreshLocation(
                samples = staleOnly,
                nowElapsedMs = nowMs,
                maxAgeMs = 120_000L,
            ),
        )
    }

    @Test
    fun `LocationResolutionPolicy usa solo proveedores compatibles con ubicacion aproximada`() {
        val api31Providers = LocationResolutionPolicy.supportedProviders(sdkInt = 31)
        assertFalse(api31Providers.contains(android.location.LocationManager.GPS_PROVIDER))
        assertTrue(api31Providers.contains(android.location.LocationManager.NETWORK_PROVIDER))
        assertTrue(api31Providers.contains(android.location.LocationManager.FUSED_PROVIDER))

        val api29Providers = LocationResolutionPolicy.supportedProviders(sdkInt = 29)
        assertFalse(api29Providers.contains(android.location.LocationManager.GPS_PROVIDER))
        assertTrue(api29Providers.contains(android.location.LocationManager.NETWORK_PROVIDER))
    }
}
