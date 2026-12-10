import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { ref } from 'vue';
import { useRewindMedley } from '@/composables/useRewindMedley';
import { isPaused, listenLocally, localPlayerRef } from '@/composables/player/state';
import type { RewindTrackItem } from '@/types';

describe('useRewindMedley.ts', () => {
	const tracks: RewindTrackItem[] = [
		{
			path: '/music/tema1.mp3',
			title: 'Tema 1',
			artist: 'Artista 1',
			album: '',
			duration: '3:20',
			play_count: 10,
			available: true,
			is_favorite: false,
		},
		{
			path: '/music/tema2.mp3',
			title: 'Tema 2',
			artist: 'Artista 2',
			album: '',
			duration: '4:00',
			play_count: 5,
			available: true,
			is_favorite: true,
		},
	];

	beforeEach(() => {
		vi.useFakeTimers();
		listenLocally.value = false;
		isPaused.value = false;
		localPlayerRef.value = null;
	});

	afterEach(() => {
		vi.useRealTimers();
		vi.restoreAllMocks();
	});

	function attachMockAudio(medley: ReturnType<typeof useRewindMedley>, duration = 200) {
		const playMock = vi.fn().mockResolvedValue(undefined);
		const pauseMock = vi.fn();
		const el = {
			volume: 1,
			currentTime: 0,
			duration,
			paused: true,
			play: playMock,
			pause: pauseMock,
		} as unknown as HTMLAudioElement;
		medley.audioRef.value = el;
		return { el, playMock, pauseMock };
	}

	it('seeks to highlight offset on loadedmetadata and advances tracks every 12s', async () => {
		const source = ref(tracks);
		const active = ref(true);
		const medley = useRewindMedley(source, active);
		const { el, playMock } = attachMockAudio(medley, 200);

		medley.startMedley();
		await vi.advanceTimersByTimeAsync(10);

		expect(playMock).toHaveBeenCalledTimes(1);
		expect(medley.currentTrack.value?.title).toBe('Tema 1');

		medley.onLoadedMetadata();
		expect(el.currentTime).toBe(60);

		await vi.advanceTimersByTimeAsync(12050);
		expect(medley.currentTrack.value?.title).toBe('Tema 2');
	});

	it('pauses local main player while Rewind opens and restores on close', async () => {
		const localPlay = vi.fn().mockResolvedValue(undefined);
		const localPause = vi.fn();
		localPlayerRef.value = {
			paused: false,
			play: localPlay,
			pause: localPause,
		} as unknown as HTMLAudioElement;
		listenLocally.value = true;
		isPaused.value = false;

		const source = ref(tracks);
		const active = ref(true);
		const medley = useRewindMedley(source, active);
		attachMockAudio(medley);

		medley.startMedley();
		await vi.advanceTimersByTimeAsync(10);
		expect(localPause).toHaveBeenCalledTimes(1);

		medley.stopMedley();
		expect(localPlay).toHaveBeenCalledTimes(1);
	});

	it('skips broken tracks cleanly on audio error and jumps on request', async () => {
		const source = ref(tracks);
		const active = ref(true);
		const medley = useRewindMedley(source, active);
		attachMockAudio(medley);

		medley.startMedley();
		await vi.advanceTimersByTimeAsync(10);
		expect(medley.currentTrack.value?.path).toBe('/music/tema1.mp3');

		medley.onAudioError();
		await vi.advanceTimersByTimeAsync(10);
		expect(medley.currentTrack.value?.path).toBe('/music/tema2.mp3');

		medley.jumpToTrack('/music/tema1.mp3');
		await vi.advanceTimersByTimeAsync(10);
		expect(medley.currentTrack.value?.path).toBe('/music/tema1.mp3');
	});
});
