import { computed, nextTick, onBeforeUnmount, ref, watch, type Ref } from 'vue';
import { apiUrl } from './useApi';
import { isPaused, listenLocally, localPlayerRef } from './player/state';
import type { RewindTrackItem } from '../types';

const CLIP_DURATION_MS = 12000;
const FADE_OUT_MS = 650;
const FADE_STEP_MS = 50;
const TARGET_VOLUME = 0.85;
const MIN_DURATION_FOR_HIGHLIGHT_SEC = 30;
const CLIP_TAIL_MARGIN_SEC = 16;

/**
 * Maneja un popurrí local de fragmentos (~12s desde el estribillo/centro de cada tema)
 * mientras el usuario recorre el Rewind anual sin interrumpir parlantes remotos.
 */
export function useRewindMedley(tracksSource: Ref<RewindTrackItem[]>, active: Ref<boolean>) {
	const audioRef = ref<HTMLAudioElement | null>(null);
	const isEnabled = ref(true);
	const isPlaying = ref(false);
	const currentIndex = ref(0);

	const playableTracks = computed(() => tracksSource.value.filter((t) => t.available && Boolean(t.path)).slice(0, 8));
	const currentTrack = computed<RewindTrackItem | null>(() => playableTracks.value[currentIndex.value] ?? null);
	const audioSrc = computed(() => {
		const path = currentTrack.value?.path;
		return path ? apiUrl(`/stream?path=${encodeURIComponent(path)}`) : '';
	});

	let clipTimer: ReturnType<typeof setTimeout> | null = null;
	let fadeTimer: ReturnType<typeof setTimeout> | null = null;
	let fadeInterval: ReturnType<typeof setInterval> | null = null;
	let pausedLocalMainPlayer = false;
	let consecutiveErrors = 0;

	function clearTimers() {
		if (clipTimer) {
			clearTimeout(clipTimer);
			clipTimer = null;
		}
		if (fadeTimer) {
			clearTimeout(fadeTimer);
			fadeTimer = null;
		}
		if (fadeInterval) {
			clearInterval(fadeInterval);
			fadeInterval = null;
		}
	}

	function pauseLocalMainIfNeeded() {
		const lp = localPlayerRef.value;
		if (listenLocally.value && lp && !lp.paused) {
			lp.pause();
			pausedLocalMainPlayer = true;
		}
	}

	function restoreLocalMainIfNeeded() {
		if (!pausedLocalMainPlayer) return;
		pausedLocalMainPlayer = false;
		const lp = localPlayerRef.value;
		if (listenLocally.value && lp && !isPaused.value) {
			void Promise.resolve(lp.play()).catch(() => {});
		}
	}

	function fadeVolume(targetVol: number, durationMs: number, onDone?: () => void) {
		if (fadeInterval) {
			clearInterval(fadeInterval);
			fadeInterval = null;
		}
		const el = audioRef.value;
		if (!el) {
			onDone?.();
			return;
		}
		const startVol = Number.isFinite(el.volume) ? el.volume : TARGET_VOLUME;
		const steps = Math.max(1, Math.round(durationMs / FADE_STEP_MS));
		let step = 0;

		fadeInterval = setInterval(() => {
			step += 1;
			const ratio = Math.min(1, step / steps);
			if (audioRef.value) {
				audioRef.value.volume = Math.max(0, Math.min(1, startVol + (targetVol - startVol) * ratio));
			}
			if (step >= steps) {
				if (fadeInterval) {
					clearInterval(fadeInterval);
					fadeInterval = null;
				}
				onDone?.();
			}
		}, FADE_STEP_MS);
	}

	function scheduleClipAdvance() {
		clearTimers();
		if (!active.value || !isEnabled.value || playableTracks.value.length === 0) return;

		fadeTimer = setTimeout(() => {
			fadeVolume(0, FADE_OUT_MS);
		}, CLIP_DURATION_MS - FADE_OUT_MS);

		clipTimer = setTimeout(() => {
			advanceTrack();
		}, CLIP_DURATION_MS);
	}

	async function playCurrentTrack() {
		clearTimers();
		if (!active.value || !isEnabled.value || !currentTrack.value) return;

		pauseLocalMainIfNeeded();
		await nextTick();
		const el = audioRef.value;
		if (!el) return;

		try {
			el.volume = 0.05;
			await el.play();
			isPlaying.value = true;
			consecutiveErrors = 0;
			fadeVolume(TARGET_VOLUME, 550);
			scheduleClipAdvance();
		} catch {
			isPlaying.value = false;
		}
	}

	function advanceTrack() {
		const list = playableTracks.value;
		if (list.length === 0) return;
		if (list.length === 1) {
			const el = audioRef.value;
			if (el && Number.isFinite(el.duration) && el.duration > MIN_DURATION_FOR_HIGHLIGHT_SEC) {
				el.currentTime = Math.min(el.duration * 0.3, Math.max(0, el.duration - CLIP_TAIL_MARGIN_SEC));
			} else if (el) {
				el.currentTime = 0;
			}
			void playCurrentTrack();
			return;
		}
		currentIndex.value = (currentIndex.value + 1) % list.length;
		void playCurrentTrack();
	}

	function jumpToTrack(path: string) {
		const idx = playableTracks.value.findIndex((t) => t.path === path);
		if (idx === -1) return;
		currentIndex.value = idx;
		if (!isEnabled.value) {
			isEnabled.value = true;
		}
		void playCurrentTrack();
	}

	function onLoadedMetadata() {
		const el = audioRef.value;
		if (!el) return;
		if (Number.isFinite(el.duration) && el.duration > MIN_DURATION_FOR_HIGHLIGHT_SEC) {
			const highlightSec = Math.min(
				Math.max(el.duration * 0.3, 18),
				Math.max(0, el.duration - CLIP_TAIL_MARGIN_SEC)
			);
			try {
				el.currentTime = highlightSec;
			} catch {
				// Algunos mocks de prueba o streams no permiten seek inmediato
			}
		}
	}

	function onAudioEnded() {
		advanceTrack();
	}

	function onAudioError() {
		consecutiveErrors += 1;
		if (consecutiveErrors >= Math.max(1, playableTracks.value.length)) {
			stopMedley();
			return;
		}
		advanceTrack();
	}

	function toggleMedley() {
		if (isEnabled.value) {
			isEnabled.value = false;
			clearTimers();
			if (audioRef.value) {
				audioRef.value.pause();
			}
			isPlaying.value = false;
		} else {
			isEnabled.value = true;
			void playCurrentTrack();
		}
	}

	function startMedley() {
		if (playableTracks.value.length === 0) return;
		currentIndex.value = 0;
		consecutiveErrors = 0;
		if (isEnabled.value) {
			void playCurrentTrack();
		}
	}

	function stopMedley() {
		clearTimers();
		if (audioRef.value) {
			audioRef.value.pause();
			try {
				audioRef.value.currentTime = 0;
			} catch {
				// Ignorar si no hay recurso cargado
			}
		}
		isPlaying.value = false;
		restoreLocalMainIfNeeded();
	}

	watch([active, () => playableTracks.value.length], ([isOpen, count]) => {
		if (isOpen && count > 0) {
			startMedley();
		} else if (!isOpen) {
			stopMedley();
		}
	});

	onBeforeUnmount(() => {
		stopMedley();
	});

	return {
		audioRef,
		audioSrc,
		currentTrack,
		isEnabled,
		isPlaying,
		playableTracks,
		jumpToTrack,
		onAudioEnded,
		onAudioError,
		onLoadedMetadata,
		startMedley,
		stopMedley,
		toggleMedley,
	};
}
