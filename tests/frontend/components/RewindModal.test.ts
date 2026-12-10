import { describe, it, expect, beforeEach, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import RewindModal from '@/components/RewindModal.vue';
import type { RewindData } from '@/types';

const sampleRewind: RewindData = {
	year: 2026,
	since_iso: '2026-01-01T00:00:00',
	total_plays: 34,
	total_minutes: 128,
	unique_tracks: 12,
	unique_artists: 6,
	peak_month: { month: 8, plays: 14 },
	favorites_in_top_count: 3,
	top_tracks: [
		{
			path: '/music/jijiji.mp3',
			title: 'Jijiji',
			artist: 'Patricio Rey',
			album: 'Oktubre',
			duration: '5:35',
			play_count: 15,
			available: true,
			is_favorite: true,
		},
		{
			path: '/music/persiana.mp3',
			title: 'Persiana Americana',
			artist: 'Soda Stereo',
			album: 'Signos',
			duration: '4:52',
			play_count: 9,
			available: true,
			is_favorite: false,
		},
	],
	top_artists: [
		{
			artist: 'Patricio Rey',
			play_count: 18,
			track_count: 3,
			top_track_title: 'Jijiji',
			cover_path: '/music/jijiji.mp3',
		},
		{
			artist: 'Soda Stereo',
			play_count: 11,
			track_count: 2,
			top_track_title: 'Persiana Americana',
			cover_path: '/music/persiana.mp3',
		},
	],
};

describe('RewindModal.vue', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
			this.setAttribute('open', '');
		});
		HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
			this.removeAttribute('open');
			this.dispatchEvent(new Event('close'));
		});
		HTMLMediaElement.prototype.play = vi.fn().mockResolvedValue(undefined);
		HTMLMediaElement.prototype.pause = vi.fn();
	});

	it('loads rewind data on open, navigates across slides, and omits batch queue CTA', async () => {
		const fetchMock = vi.fn().mockResolvedValue({
			ok: true,
			json: () => Promise.resolve({ status: 'ok', data: sampleRewind }),
		} as unknown as Response);
		global.fetch = fetchMock as unknown as typeof fetch;

		const wrapper = mount(RewindModal, {
			props: { open: true, year: 2026 },
		});
		await flushPromises();

		expect(fetchMock).toHaveBeenCalledWith('/rewind?year=2026');
		// Slide 0: Portada / resumen general
		expect(wrapper.text()).toContain('2026');
		expect(wrapper.text()).toContain('34');
		expect(wrapper.text()).toContain('128');

		// Avanzar a Artista #1
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		expect(wrapper.text()).toContain('Patricio Rey');
		expect(wrapper.text()).toContain('18');

		// Avanzar a Top Artistas
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		expect(wrapper.text()).toContain('Soda Stereo');

		// Avanzar a Top Temas
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		expect(wrapper.text()).toContain('Persiana Americana');

		// Avanzar al último slide (Resumen) y verificar ausencia de botón de cola en lote
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		expect(wrapper.text()).toContain('Agosto');
		expect(wrapper.text()).not.toContain('Armar ronda');
	});

	it('streams background medley audio of top tracks and allows muting/pausing', async () => {
		global.fetch = vi.fn().mockResolvedValue({
			ok: true,
			json: () => Promise.resolve({ status: 'ok', data: sampleRewind }),
		} as unknown as Response) as unknown as typeof fetch;

		const wrapper = mount(RewindModal, {
			props: { open: true, year: 2026 },
		});
		await flushPromises();

		const audio = wrapper.find('audio');
		expect(audio.exists()).toBe(true);
		expect(audio.attributes('src')).toContain('/stream?path=');
		expect(wrapper.text()).toContain('Jijiji');

		const toggleAudioBtn = wrapper.find('[data-testid="rewind-medley-toggle"]');
		expect(toggleAudioBtn.exists()).toBe(true);
		await toggleAudioBtn.trigger('click');
		expect(HTMLMediaElement.prototype.pause).toHaveBeenCalled();
	});

	it('renders friendly empty state when there are no plays for the year', async () => {
		global.fetch = vi.fn().mockResolvedValue({
			ok: true,
			json: () =>
				Promise.resolve({
					status: 'ok',
					data: {
						year: 2026,
						since_iso: '2026-01-01T00:00:00',
						total_plays: 0,
						total_minutes: 0,
						unique_tracks: 0,
						unique_artists: 0,
						peak_month: null,
						favorites_in_top_count: 0,
						top_tracks: [],
						top_artists: [],
					},
				}),
		} as unknown as Response) as unknown as typeof fetch;

		const wrapper = mount(RewindModal, {
			props: { open: true, year: 2026 },
		});
		await flushPromises();

		expect(wrapper.text()).toContain('Todavía está arrancando');
	});

	it('displays artist photos in top artist slides and falls back to CoverImage on error', async () => {
		const { clearArtistImageCache } = await import('@/composables/useArtistImage');
		clearArtistImageCache();
		localStorage.clear();

		global.fetch = vi.fn().mockImplementation((url: string) => {
			if (url.startsWith('/rewind')) {
				return Promise.resolve({
					ok: true,
					json: () => Promise.resolve({ status: 'ok', data: sampleRewind }),
				} as unknown as Response);
			}
			if (url.includes('/api/artists/image') && url.includes('Patricio%20Rey')) {
				return Promise.resolve({
					ok: true,
					json: () =>
						Promise.resolve({
							artist: 'Patricio Rey',
							found: true,
							source: 'deezer',
							profile_url: 'https://dz/patricio_xl.jpg',
							backdrop_url: 'https://dz/patricio_xl.jpg',
							sizes: { xl: 'https://dz/patricio_xl.jpg', medium: 'https://dz/patricio_m.jpg' },
						}),
				} as unknown as Response);
			}
			return Promise.resolve({
				ok: true,
				json: () => Promise.resolve({ found: false }),
			} as unknown as Response);
		}) as unknown as typeof fetch;

		const wrapper = mount(RewindModal, {
			props: { open: true, year: 2026 },
		});
		await flushPromises();

		// Slide 1: Artista #1 muestra foto de Deezer
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		await flushPromises();
		const heroImg = wrapper.find('[data-testid="rewind-top-artist-img"]');
		expect(heroImg.exists()).toBe(true);
		expect(heroImg.attributes('src')).toBe('https://dz/patricio_xl.jpg');
		expect(heroImg.attributes('referrerpolicy')).toBe('no-referrer');

		// Slide 2: Top Artistas muestra foto para Patricio Rey y fallback CoverImage para Soda Stereo
		await wrapper.find('[data-testid="rewind-next-btn"]').trigger('click');
		await flushPromises();
		const listImgs = wrapper.findAll('[data-testid="rewind-artist-item-img"]');
		expect(listImgs.length).toBe(1);
		expect(listImgs[0].attributes('src')).toBe('https://dz/patricio_m.jpg');

		// Si falla la imagen de Deezer, cae a CoverImage
		await listImgs[0].trigger('error');
		await flushPromises();
		expect(wrapper.findAll('[data-testid="rewind-artist-item-img"]').length).toBe(0);
	});
});
