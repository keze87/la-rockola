// Store de dominio para la biblioteca musical, estado de escaneo, favoritos y búsqueda.

import { useUrlSearchParams } from '@vueuse/core';
import { computed, ref } from 'vue';
import Fuse from 'fuse.js';
import type { ScanStatus, Track } from '../types';

export const currentTracks = ref<Track[]>([]);
export const favorites = ref<string[]>([]);
export const favoritesSet = computed(() => new Set(favorites.value));
export const isScanning = ref<boolean>(false);
export const scanStatus = ref<ScanStatus>({
	is_scanning: false,
	is_analyzing_mood: false,
	phase: 'idle',
	current: 0,
	total: 0,
	message: '',
});
export const librarySearchQuery = ref<string>('');
export const originalTracks = ref<Track[]>([]);
export const trackMap = ref<Record<string, Track>>({});
export const urlMetadata = ref<Record<string, Track>>({});
export const urlParams = useUrlSearchParams<{ vibra?: string }>('history');

/** Lee una semilla numérica válida de `vibra` priorizando la URL activa sobre el store reactivo. */
export function readUrlVibraSeed(): string | undefined {
	if (typeof window !== 'undefined' && window.location.search) {
		try {
			const params = new URLSearchParams(window.location.search);
			if (params.has('vibra')) {
				const raw = params.get('vibra')?.trim() || '';
				return /^\d+$/.test(raw) ? raw : undefined;
			}
		} catch {
			// Ignorar query strings malformados
		}
	}
	const fromStore = typeof urlParams.vibra === 'string' ? urlParams.vibra.trim() : '';
	return /^\d+$/.test(fromStore) ? fromStore : undefined;
}
export const activeSort = ref<'time' | 'artist' | 'mood' | 'shuffle'>('time');
export const defaultSort = ref<'time' | 'artist' | 'mood' | 'shuffle'>('time');
export const hasUserSelectedSort = ref<boolean>(false);
export const showFavoritesOnly = ref<boolean>(false);

export const fuse = computed(() => {
	return new Fuse(currentTracks.value, {
		keys: ['title', 'artist', 'display_title', 'display_artist'],
		threshold: 0.3,
		ignoreLocation: true,
	});
});

export const filteredTracks = computed(() => {
	let tracks = currentTracks.value;

	if (showFavoritesOnly.value) {
		const favSet = new Set(favorites.value);
		tracks = tracks.filter((t) => favSet.has(t.path));
	}

	const query = librarySearchQuery.value.trim();
	if (!query) return tracks;

	return fuse.value.search(query).map((result) => result.item);
});

export function useLibraryStore() {
	return {
		activeSort,
		currentTracks,
		defaultSort,
		favorites,
		filteredTracks,
		hasUserSelectedSort,
		isScanning,
		scanStatus,
		showFavoritesOnly,
		librarySearchQuery,
		originalTracks,
		trackMap,
		urlMetadata,
		urlParams,
	};
}
