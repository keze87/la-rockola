package ar.carpincho.rockola

import android.media.AudioDeviceInfo
import android.media.AudioManager
import androidx.media3.common.Player
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AndroidAudioPlayerTransitionTest {

    @Test
    fun `mantiene reproducción activa mientras buffering o cargando tema siguiente`() {
        assertTrue(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = true,
                playWhenReady = true,
                playbackState = Player.STATE_READY,
                isLoadingMedia = false,
            ),
        )
        assertTrue(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = true,
                playbackState = Player.STATE_BUFFERING,
                isLoadingMedia = false,
            ),
        )
        assertTrue(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = true,
                playbackState = Player.STATE_IDLE,
                isLoadingMedia = true,
            ),
        )
        assertTrue(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = true,
                playbackState = Player.STATE_ENDED,
                isLoadingMedia = false,
            ),
        )
    }

    @Test
    fun `desactiva reproducción cuando está en pausa o detenido sin carga en curso`() {
        assertFalse(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = false,
                playbackState = Player.STATE_READY,
                isLoadingMedia = false,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = false,
                playbackState = Player.STATE_BUFFERING,
                isLoadingMedia = true,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = true,
                playbackState = Player.STATE_IDLE,
                isLoadingMedia = false,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = false,
                playbackState = Player.STATE_ENDED,
                isLoadingMedia = false,
            ),
        )
    }

    @Test
    fun `ganancia propia del reproductor preserva volumen al mutear y desmutear`() {
        assertEquals(0.55f, AndroidAudioPlayer.computePlayerGain(55.0, muted = false), 0.001f)
        assertEquals(0.0f, AndroidAudioPlayer.computePlayerGain(55.0, muted = true), 0.001f)
        assertEquals(1.0f, AndroidAudioPlayer.computePlayerGain(150.0, muted = false), 0.001f)
        assertEquals(0.0f, AndroidAudioPlayer.computePlayerGain(-10.0, muted = false), 0.001f)
    }

    @Test
    fun `conversion de porcentaje a indice STREAM_MUSIC clampa y redondea`() {
        assertEquals(0, AndroidAudioPlayer.computeStreamIndex(-5.0, maxStreamVolume = 15))
        assertEquals(8, AndroidAudioPlayer.computeStreamIndex(50.0, maxStreamVolume = 15))
        assertEquals(15, AndroidAudioPlayer.computeStreamIndex(120.0, maxStreamVolume = 15))
        assertEquals(0, AndroidAudioPlayer.computePercentFromStream(0, maxStreamVolume = 15))
        assertEquals(53, AndroidAudioPlayer.computePercentFromStream(8, maxStreamVolume = 15))
        assertEquals(100, AndroidAudioPlayer.computePercentFromStream(15, maxStreamVolume = 15))
    }

    @Test
    fun `ganancia de cortina radial escala por volumen maestro, ratio, fade y mute`() {
        assertEquals(0.05f, AndroidAudioPlayer.computeBedGain(50.0, muted = false, bedRatio = 0.1f, fadeEnvelope = 1.0f), 0.0001f)
        assertEquals(0.025f, AndroidAudioPlayer.computeBedGain(50.0, muted = false, bedRatio = 0.1f, fadeEnvelope = 0.5f), 0.0001f)
        assertEquals(0.0f, AndroidAudioPlayer.computeBedGain(80.0, muted = true, bedRatio = 0.1f, fadeEnvelope = 1.0f), 0.0001f)
        assertEquals(0.0f, AndroidAudioPlayer.computeBedGain(80.0, muted = false, bedRatio = -0.2f, fadeEnvelope = 1.0f), 0.0001f)
    }

    @Test
    fun `envolvente de fade de cortina sube en fade-in y baja al acercarse el fin del anuncio`() {
        assertEquals(0.0f, AndroidAudioPlayer.computeBedFadeEnvelope(elapsedMs = 0L, durationMs = 10000L), 0.001f)
        assertEquals(0.5f, AndroidAudioPlayer.computeBedFadeEnvelope(elapsedMs = 500L, durationMs = 10000L), 0.001f)
        assertEquals(1.0f, AndroidAudioPlayer.computeBedFadeEnvelope(elapsedMs = 5000L, durationMs = 10000L), 0.001f)
        assertEquals(0.5f, AndroidAudioPlayer.computeBedFadeEnvelope(elapsedMs = 9250L, durationMs = 10000L), 0.001f)
        assertEquals(0.0f, AndroidAudioPlayer.computeBedFadeEnvelope(elapsedMs = 10000L, durationMs = 10000L), 0.001f)
    }

    @Test
    fun `cortina radial acompaña supresion transitoria de audio focus`() {
        assertFalse(AndroidAudioPlayer.isBedSuppressed(Player.PLAYBACK_SUPPRESSION_REASON_NONE))
        assertTrue(AndroidAudioPlayer.isBedSuppressed(Player.PLAYBACK_SUPPRESSION_REASON_TRANSIENT_AUDIO_FOCUS_LOSS))
        // Referencia explícita al método renombrado getPlayerVolumePercent y getSystemVolumePercent
        val methodRef: (AndroidAudioPlayer) -> Int = AndroidAudioPlayer::getPlayerVolumePercent
        val sysMethodRef: (AndroidAudioPlayer) -> Int = AndroidAudioPlayer::getSystemVolumePercent
        assertTrue(methodRef.toString().isNotEmpty())
        assertTrue(sysMethodRef.toString().isNotEmpty())
    }

    @Test
    fun `detecta locucion radial y aplica ganancia de refuerzo para igualar musica`() {
        assertTrue(AndroidAudioPlayer.isRadioAnnouncementMedia("/data/user/0/ar.carpincho.rockola/files/radio_announcement.mp3"))
        assertTrue(AndroidAudioPlayer.isRadioAnnouncementMedia("file:///tmp/pregen_radio_voice.mp3"))
        assertFalse(AndroidAudioPlayer.isRadioAnnouncementMedia("content://com.android.externalstorage/music/tema.mp3"))
        assertEquals(1000, AndroidAudioPlayer.computeRadioBoostMb("/data/files/radio_announcement.mp3"))
        assertEquals(0, AndroidAudioPlayer.computeRadioBoostMb("content://music/tema.mp3"))
    }

    @Test
    fun `mantiene servicio activo durante supresion transitoria de llamada`() {
        assertTrue(
            AndroidAudioPlayer.shouldKeepPlaybackActive(
                isPlaying = false,
                playWhenReady = true,
                playbackState = Player.STATE_READY,
                isLoadingMedia = false,
                playbackSuppressionReason = Player.PLAYBACK_SUPPRESSION_REASON_TRANSIENT_AUDIO_FOCUS_LOSS,
            ),
        )
    }

    @Test
    fun `marca y limpia motivo de auto-reanudacion segun pausa automatica o manual`() {
        val afterNoisy = AndroidAudioPlayer.resolveAutoResumeOnPlayWhenReadyChanged(
            current = AndroidAudioPlayer.AutoResumeReason.NONE,
            playWhenReady = false,
            reason = Player.PLAY_WHEN_READY_CHANGE_REASON_AUDIO_BECOMING_NOISY,
            isInCall = false,
        )
        assertEquals(AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY, afterNoisy)

        val afterCallFocusLoss = AndroidAudioPlayer.resolveAutoResumeOnPlayWhenReadyChanged(
            current = AndroidAudioPlayer.AutoResumeReason.NONE,
            playWhenReady = false,
            reason = Player.PLAY_WHEN_READY_CHANGE_REASON_AUDIO_FOCUS_LOSS,
            isInCall = true,
        )
        assertEquals(AndroidAudioPlayer.AutoResumeReason.AUDIO_FOCUS_LOSS, afterCallFocusLoss)

        // Si otra app de música tomó el foco sin llamada, no reanudar automáticamente
        val afterExternalPlayer = AndroidAudioPlayer.resolveAutoResumeOnPlayWhenReadyChanged(
            current = AndroidAudioPlayer.AutoResumeReason.NONE,
            playWhenReady = false,
            reason = Player.PLAY_WHEN_READY_CHANGE_REASON_AUDIO_FOCUS_LOSS,
            isInCall = false,
        )
        assertEquals(AndroidAudioPlayer.AutoResumeReason.NONE, afterExternalPlayer)

        // Si el usuario pausó manualmente, limpia el estado pendiente
        val afterUserPause = AndroidAudioPlayer.resolveAutoResumeOnPlayWhenReadyChanged(
            current = afterNoisy,
            playWhenReady = false,
            reason = Player.PLAY_WHEN_READY_CHANGE_REASON_USER_REQUEST,
            isInCall = false,
        )
        assertEquals(AndroidAudioPlayer.AutoResumeReason.NONE, afterUserPause)
    }

    @Test
    fun `solo reanuda al reconectar auricular si se pauso por becoming noisy`() {
        assertTrue(AndroidAudioPlayer.isHeadsetAudioDeviceType(AudioDeviceInfo.TYPE_WIRED_HEADSET))
        assertTrue(AndroidAudioPlayer.isHeadsetAudioDeviceType(AudioDeviceInfo.TYPE_BLUETOOTH_A2DP))
        assertFalse(AndroidAudioPlayer.isHeadsetAudioDeviceType(AudioDeviceInfo.TYPE_BUILTIN_SPEAKER))

        assertTrue(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY,
                addedDeviceIsSinkHeadset = true,
                hasCurrentMedia = true,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.NONE,
                addedDeviceIsSinkHeadset = true,
                hasCurrentMedia = true,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY,
                addedDeviceIsSinkHeadset = false,
                hasCurrentMedia = true,
            ),
        )
        assertTrue(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY,
                addedDeviceIsSinkHeadset = true,
                hasCurrentMedia = true,
                elapsedSinceNoisyMs = AndroidAudioPlayer.HEADSET_AUTO_RESUME_TIMEOUT_MS,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY,
                addedDeviceIsSinkHeadset = true,
                hasCurrentMedia = true,
                elapsedSinceNoisyMs = AndroidAudioPlayer.HEADSET_AUTO_RESUME_TIMEOUT_MS + 1L,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeOnHeadsetConnected(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.BECOMING_NOISY,
                addedDeviceIsSinkHeadset = true,
                hasCurrentMedia = true,
                elapsedSinceNoisyMs = -1L,
            ),
        )
    }

    @Test
    fun `solo reanuda tras llamada cuando audio vuelve a MODE_NORMAL`() {
        assertTrue(AndroidAudioPlayer.isAudioInCallMode(AudioManager.MODE_IN_CALL))
        assertTrue(AndroidAudioPlayer.isAudioInCallMode(AudioManager.MODE_IN_COMMUNICATION))
        assertFalse(AndroidAudioPlayer.isAudioInCallMode(AudioManager.MODE_NORMAL))

        assertTrue(
            AndroidAudioPlayer.shouldAutoResumeAfterCall(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.AUDIO_FOCUS_LOSS,
                audioMode = AudioManager.MODE_NORMAL,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeAfterCall(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.AUDIO_FOCUS_LOSS,
                audioMode = AudioManager.MODE_IN_CALL,
            ),
        )
        assertFalse(
            AndroidAudioPlayer.shouldAutoResumeAfterCall(
                pendingReason = AndroidAudioPlayer.AutoResumeReason.NONE,
                audioMode = AudioManager.MODE_NORMAL,
            ),
        )
    }
}
