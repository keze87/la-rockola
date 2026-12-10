import { describe, it, expect, beforeEach, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { toast } from 'vue-sonner';
import TopTab from '@/components/TopTab.vue';
import {
	currentTrackPath,
	favorites,
	historyState,
	isPaused,
	queueState,
	topPlayedState,
	trackMap,
} from '@/composables/player/state';

vi.mock('vue-sonner', () => {
	const fn = vi.fn();
	(fn as unknown as Record<string, unknown>).success = vi.fn();
	(fn as unknown as Record<string, unknown>).warning = vi.fn();
	(fn as unknown as Record<string, unknown>).error = vi.fn();
	return { toast: fn };
});

describe('TopTab.vue', () => {
	let fetchMock: ReturnType<typeof vi.fn>;

	beforeEach(() => {
		vi.clearAllMocks();
		fetchMock = vi.fn().mockResolvedValue({
			ok: true,
			json: () => Promise.resolve({ status: 'ok', data: [] }),
		} as unknown as Response);
		global.fetch = fetchMock as unknown as typeof fetch;

		currentTrackPath.value = null;
		isPaused.value = false;
		queueState.value = [];
		historyState.value = [];
		favorites.value = [];
		topPlayedState.value = [];
		trackMap.value = {
			'/music/classic1.mp3': {
				path: '/music/classic1.mp3',
				display_title: 'Jijiji',
				display_artist: 'Patricio Rey',
				title: 'Jijiji',
				artist: 'Patricio Rey',
				duration_str: '5:35',
			},
			'/music/classic2.mp3': {
				path: '/music/classic2.mp3',
				display_title: 'De Música Ligera',
				display_artist: 'Soda Stereo',
				title: 'De Música Ligera',
				artist: 'Soda Stereo',
				duration_str: '3:32',
			},
		};
	});

	it('renders empty state when no tracks have been played', () => {
		const wrapper = mount(TopTab);
		expect(wrapper.text()).toContain('Todavía no sonó nada, maestro.');
	});

	it('renders ranked top played tracks with play counts', () => {
		topPlayedState.value = [
			{ path: '/music/classic1.mp3', count: 42 },
			{ path: '/music/classic2.mp3', count: 1 },
		];

		const wrapper = mount(TopTab);
		expect(wrapper.text()).toContain('#1');
		expect(wrapper.text()).toContain('Jijiji');
		expect(wrapper.text()).toContain('Patricio Rey • Sonó 42 veces');

		expect(wrapper.text()).toContain('#2');
		expect(wrapper.text()).toContain('De Música Ligera');
		expect(wrapper.text()).toContain('Soda Stereo • Sonó 1 vez');
		expect(wrapper.text()).not.toContain('Sonó 1 veces');

		const rows = wrapper.findAll('li');
		expect(rows[0].classes()).toContain('select-none');
	});

	it('toggles track queue without showing toast when top played row is clicked', async () => {
		topPlayedState.value = [{ path: '/music/classic1.mp3', count: 42 }];

		const wrapper = mount(TopTab);
		const row = wrapper.find('li');
		await row.trigger('click');

		expect(fetchMock).toHaveBeenCalledWith(
			'/command',
			expect.objectContaining({
				method: 'POST',
				body: JSON.stringify({
					cmd: 'toggle_queue',
					path: '/music/classic1.mp3',
				}),
			})
		);
		expect(toast).not.toHaveBeenCalled();
	});

	it('pauses current track when clicking the currently playing top track', async () => {
		topPlayedState.value = [{ path: '/music/classic1.mp3', count: 42 }];
		currentTrackPath.value = '/music/classic1.mp3';

		const wrapper = mount(TopTab);
		await wrapper.find('li').trigger('click');

		expect(fetchMock).toHaveBeenCalledWith(
			'/command',
			expect.objectContaining({
				method: 'POST',
				body: JSON.stringify({ cmd: 'pause' }),
			})
		);
		expect(toast).not.toHaveBeenCalled();
	});

	it('renders equalizer for current track, queue badge when queued, and history badge when already played', () => {
		topPlayedState.value = [
			{ path: '/music/classic1.mp3', count: 42 },
			{ path: '/music/classic2.mp3', count: 10 },
		];
		currentTrackPath.value = '/music/classic1.mp3';
		queueState.value = ['/music/classic2.mp3'];

		const wrapper = mount(TopTab);
		expect(wrapper.find('.equalizer').exists()).toBe(true);
		expect(wrapper.find('#current-library-row').exists()).toBe(true);
		// #2 está primero en cola -> badge '1'
		expect(wrapper.findAll('li')[1].text()).toContain('1');

		// Ahora classic2 salió de cola y quedó en historial
		queueState.value = [];
		historyState.value = ['/music/classic2.mp3'];
		const wrapperHistory = mount(TopTab);
		expect(wrapperHistory.findAll('li')[1].find('.played-indicator').exists()).toBe(true);
	});

	it('opens Rewind modal when the Rewind banner button is clicked', async () => {
		fetchMock.mockResolvedValue({
			ok: true,
			json: () =>
				Promise.resolve({
					status: 'ok',
					data: {
						year: 2026,
						since_iso: '2026-01-01T00:00:00',
						total_plays: 12,
						total_minutes: 48,
						unique_tracks: 4,
						unique_artists: 3,
						peak_month: { month: 7, plays: 6 },
						favorites_in_top_count: 2,
						top_tracks: [
							{
								path: '/music/classic1.mp3',
								title: 'Jijiji',
								artist: 'Patricio Rey',
								album: 'Oktubre',
								duration: '5:35',
								play_count: 8,
								available: true,
								is_favorite: true,
							},
						],
						top_artists: [
							{
								artist: 'Patricio Rey',
								play_count: 8,
								track_count: 1,
								top_track_title: 'Jijiji',
								cover_path: '/music/classic1.mp3',
							},
						],
					},
				}),
		});

		const wrapper = mount(TopTab);
		const rewindBtn = wrapper.find('[data-testid="open-rewind-btn"]');
		expect(rewindBtn.exists()).toBe(true);
		expect(rewindBtn.element.parentElement?.className).toContain('pt-');
		await rewindBtn.trigger('click');
		await flushPromises();

		expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/rewind/));
		expect(wrapper.find('[data-testid="rewind-dialog"]').exists()).toBe(true);
	});
});
