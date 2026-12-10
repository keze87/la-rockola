import { describe, it, expect, beforeEach, vi } from 'vitest';
import { ref, nextTick } from 'vue';
import { flushPromises } from '@vue/test-utils';
import { useArtistImage, clearArtistImageCache } from '@/composables/useArtistImage';

describe('useArtistImage', () => {
	beforeEach(() => {
		clearArtistImageCache();
		localStorage.clear();
		vi.clearAllMocks();
	});

	it('fetches artist image, caches in memory and localStorage, and exposes profile/backdrop URLs', async () => {
		const fetchMock = vi.fn().mockResolvedValue({
			ok: true,
			json: () =>
				Promise.resolve({
					artist: 'Charly García',
					found: true,
					source: 'deezer+theaudiodb',
					profile_url: 'https://dz/charly_xl.jpg',
					backdrop_url: 'https://tadb/charly_fanart.jpg',
					sizes: {
						small: 'https://dz/charly_s.jpg',
						medium: 'https://dz/charly_m.jpg',
						big: 'https://dz/charly_b.jpg',
						xl: 'https://dz/charly_xl.jpg',
					},
					fanart_url: 'https://tadb/charly_fanart.jpg',
					banner_url: null,
				}),
		} as unknown as Response);
		global.fetch = fetchMock;

		const { profileUrl, backdropUrl } = useArtistImage('Charly García', { includeFanart: true });
		await flushPromises();

		expect(fetchMock).toHaveBeenCalledTimes(1);
		expect(fetchMock.mock.calls[0][0]).toContain(
			'/api/artists/image?artist=Charly%20Garc%C3%ADa&include_fanart=true'
		);
		expect(profileUrl.value).toBe('https://dz/charly_xl.jpg');
		expect(backdropUrl.value).toBe('https://tadb/charly_fanart.jpg');

		// Segunda llamada sale de caché sin volver a llamar a fetch
		const { backdropUrl: cachedBackdrop } = useArtistImage('Charly García', { includeFanart: true });
		await flushPromises();
		expect(cachedBackdrop.value).toBe('https://tadb/charly_fanart.jpg');
		expect(fetchMock).toHaveBeenCalledTimes(1);
	});

	it('aborts stale request when artist changes quickly and clears URLs on image error', async () => {
		const signals: AbortSignal[] = [];
		const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
			if (init?.signal) signals.push(init.signal);
			return new Promise((resolve) => {
				setTimeout(() => {
					resolve({
						ok: true,
						json: () =>
							Promise.resolve({
								artist: 'Soda Stereo',
								found: true,
								source: 'deezer',
								profile_url: 'https://dz/soda_xl.jpg',
								backdrop_url: 'https://dz/soda_xl.jpg',
								sizes: { xl: 'https://dz/soda_xl.jpg' },
							}),
					} as unknown as Response);
				}, 10);
			});
		});
		global.fetch = fetchMock;

		const artist = ref<string | null>('Los Redondos');
		const { profileUrl, onImageError } = useArtistImage(artist);
		await nextTick();

		artist.value = 'Soda Stereo';
		await nextTick();

		expect(signals[0]?.aborted).toBe(true);

		await new Promise((r) => setTimeout(r, 25));
		await flushPromises();
		expect(profileUrl.value).toBe('https://dz/soda_xl.jpg');

		onImageError();
		expect(profileUrl.value).toBeNull();
	});

	it('skips network fetch for placeholder or empty artist names', async () => {
		const fetchMock = vi.fn();
		global.fetch = fetchMock;

		const { profileUrl, backdropUrl } = useArtistImage('Desconocido');
		await flushPromises();

		expect(fetchMock).not.toHaveBeenCalled();
		expect(profileUrl.value).toBeNull();
		expect(backdropUrl.value).toBeNull();
	});
});
