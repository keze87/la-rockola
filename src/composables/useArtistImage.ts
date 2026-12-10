import { computed, getCurrentScope, onScopeDispose, ref, toValue, watch, type MaybeRefOrGetter } from 'vue';
import { apiOriginRef, apiUrl } from './useApi';
import { isNativeAndroidHost } from './useAndroidHost';

export interface ArtistImageSizes {
	small?: string | null;
	medium?: string | null;
	big?: string | null;
	xl?: string | null;
}

export interface ArtistImageResult {
	artist: string;
	found: boolean;
	source: string;
	profile_url: string | null;
	backdrop_url: string | null;
	sizes: ArtistImageSizes;
	fanart_url?: string | null;
	banner_url?: string | null;
}

export interface UseArtistImageOptions {
	includeFanart?: MaybeRefOrGetter<boolean>;
	size?: MaybeRefOrGetter<'small' | 'medium' | 'big' | 'xl'>;
}

const STORAGE_KEY = 'rockola_artist_images_v1';
const HIT_TTL_MS = 7 * 24 * 60 * 60 * 1000;
const MISS_TTL_MS = 24 * 60 * 60 * 1000;
const MAX_CACHE_ENTRIES = 200;

const IGNORED_ARTISTS = new Set([
	'',
	'desconocido',
	'unknown',
	'unknown artist',
	'nadie',
	'various artists',
	'varios artistas',
	'transmision de cabina',
	'transmisión de cabina',
]);

interface CachedArtistEntry {
	data: ArtistImageResult;
	cachedAt: number;
}

const memoryCache = new Map<string, CachedArtistEntry>();
const brokenUrlsRef = ref<Set<string>>(new Set());

watch(apiOriginRef, () => {
	// Si cambia el origen del servidor (modo remoto Android), limpiamos URLs fallidas transitorias
	brokenUrlsRef.value = new Set();
});

export function clearArtistImageCache(): void {
	memoryCache.clear();
	brokenUrlsRef.value = new Set();
}

export function markArtistImageUrlBroken(url: string | null | undefined): void {
	if (!url) return;
	const next = new Set(brokenUrlsRef.value);
	next.add(url);
	brokenUrlsRef.value = next;
}

export function markArtistResultBroken(result: ArtistImageResult | null | undefined): void {
	if (!result) return;
	const next = new Set(brokenUrlsRef.value);
	const urls = [
		result.profile_url,
		result.backdrop_url,
		result.fanart_url,
		result.banner_url,
		result.sizes?.small,
		result.sizes?.medium,
		result.sizes?.big,
		result.sizes?.xl,
	];
	for (const u of urls) {
		if (u) next.add(u);
	}
	brokenUrlsRef.value = next;
}

export function isArtistImageUrlBroken(url: string | null | undefined): boolean {
	return Boolean(url && brokenUrlsRef.value.has(url));
}

function normalizeCacheKey(artist: string, includeFanart: boolean): string {
	return `${artist.trim().toLowerCase()}|${includeFanart ? '1' : '0'}`;
}

export function isValidArtistQuery(artist: string | null | undefined): boolean {
	if (!artist) return false;
	const norm = artist.trim().toLowerCase();
	if (!norm || IGNORED_ARTISTS.has(norm)) return false;
	if (norm.includes('acomodando los micrófonos')) return false;
	return true;
}

function readStorageCache(): Record<string, CachedArtistEntry> {
	if (typeof localStorage === 'undefined') return {};
	try {
		const raw = localStorage.getItem(STORAGE_KEY);
		if (!raw) return {};
		const parsed = JSON.parse(raw);
		return parsed && typeof parsed === 'object' ? (parsed as Record<string, CachedArtistEntry>) : {};
	} catch {
		return {};
	}
}

function writeStorageCache(entries: Record<string, CachedArtistEntry>): void {
	if (typeof localStorage === 'undefined') return;
	try {
		const keys = Object.keys(entries);
		if (keys.length > MAX_CACHE_ENTRIES) {
			keys.sort((a, b) => (entries[b]?.cachedAt ?? 0) - (entries[a]?.cachedAt ?? 0));
			const trimmed: Record<string, CachedArtistEntry> = {};
			for (const k of keys.slice(0, MAX_CACHE_ENTRIES)) {
				trimmed[k] = entries[k];
			}
			localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
			return;
		}
		localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
	} catch {
		// Cuota de almacenamiento llena o deshabilitada: seguimos solo con RAM
	}
}

function getCachedEntry(key: string): ArtistImageResult | null {
	const now = Date.now();
	const mem = memoryCache.get(key);
	if (mem) {
		const ttl = mem.data.found ? HIT_TTL_MS : MISS_TTL_MS;
		if (now - mem.cachedAt <= ttl) return mem.data;
		memoryCache.delete(key);
	}

	const stored = readStorageCache();
	const entry = stored[key];
	if (entry && entry.data) {
		const ttl = entry.data.found ? HIT_TTL_MS : MISS_TTL_MS;
		if (now - entry.cachedAt <= ttl) {
			memoryCache.set(key, entry);
			return entry.data;
		}
	}
	return null;
}

function setCachedEntry(key: string, data: ArtistImageResult): void {
	const entry: CachedArtistEntry = { data, cachedAt: Date.now() };
	if (memoryCache.size >= MAX_CACHE_ENTRIES) {
		const oldest = memoryCache.keys().next().value;
		if (oldest !== undefined) memoryCache.delete(oldest);
	}
	memoryCache.set(key, entry);

	const stored = readStorageCache();
	stored[key] = entry;
	writeStorageCache(stored);
}

export function pickArtistProfileUrl(
	result: ArtistImageResult | null,
	preferredSize: 'small' | 'medium' | 'big' | 'xl' = 'xl'
): string | null {
	if (!result || !result.found) return null;
	const sizes = result.sizes || {};
	const candidates: (string | null | undefined)[] =
		preferredSize === 'medium'
			? [sizes.medium, sizes.big, sizes.xl, result.profile_url, sizes.small]
			: preferredSize === 'small'
				? [sizes.small, sizes.medium, result.profile_url]
				: preferredSize === 'big'
					? [sizes.big, sizes.xl, result.profile_url, sizes.medium]
					: [sizes.xl, result.profile_url, sizes.big, sizes.medium, sizes.small];

	for (const url of candidates) {
		if (url && !isArtistImageUrlBroken(url)) return url;
	}
	return null;
}

export async function fetchArtistImage(
	artist: string,
	options: { includeFanart?: boolean; signal?: AbortSignal } = {}
): Promise<ArtistImageResult | null> {
	const cleanArtist = artist.trim();
	const includeFanart = Boolean(options.includeFanart);
	if (!isValidArtistQuery(cleanArtist)) return null;
	if (isNativeAndroidHost() && !apiOriginRef.value) return null;
	if (typeof fetch !== 'function') return null;

	const cacheKey = normalizeCacheKey(cleanArtist, includeFanart);
	const cached = getCachedEntry(cacheKey);
	if (cached) return cached;

	const endpoint = `/api/artists/image?artist=${encodeURIComponent(cleanArtist)}&include_fanart=${includeFanart ? 'true' : 'false'}`;
	const res = await fetch(apiUrl(endpoint), options.signal ? { signal: options.signal } : undefined);
	if (!res || !res.ok || typeof res.json !== 'function') return null;

	const data = (await res.json()) as Partial<ArtistImageResult> | null;
	if (!data || typeof data.found !== 'boolean') return null;

	const normalized: ArtistImageResult = {
		artist: data.artist || cleanArtist,
		found: data.found,
		source: data.source || 'none',
		profile_url: data.profile_url ?? null,
		backdrop_url: data.backdrop_url ?? null,
		sizes: data.sizes ?? {},
		fanart_url: data.fanart_url ?? null,
		banner_url: data.banner_url ?? null,
	};
	setCachedEntry(cacheKey, normalized);
	return normalized;
}

export function useArtistImage(
	artistSource: MaybeRefOrGetter<string | null | undefined>,
	options: UseArtistImageOptions = {}
) {
	const result = ref<ArtistImageResult | null>(null);
	const isLoading = ref(false);
	let activeAbort: AbortController | null = null;
	let requestSeq = 0;

	const artistName = computed(() => (toValue(artistSource) ?? '').trim());
	const includeFanart = computed(() => Boolean(toValue(options.includeFanart)));
	const preferredSize = computed(() => toValue(options.size) ?? 'xl');

	async function load() {
		if (activeAbort) {
			activeAbort.abort();
			activeAbort = null;
		}

		const currentArtist = artistName.value;
		const fanartFlag = includeFanart.value;
		const seq = ++requestSeq;

		if (!isValidArtistQuery(currentArtist)) {
			result.value = null;
			isLoading.value = false;
			return;
		}

		const controller = new AbortController();
		activeAbort = controller;
		isLoading.value = true;

		try {
			const data = await fetchArtistImage(currentArtist, {
				includeFanart: fanartFlag,
				signal: controller.signal,
			});
			if (seq === requestSeq && !controller.signal.aborted) {
				result.value = data;
			}
		} catch (err) {
			if ((err as { name?: string })?.name !== 'AbortError' && seq === requestSeq) {
				result.value = null;
			}
		} finally {
			if (seq === requestSeq) {
				isLoading.value = false;
				if (activeAbort === controller) {
					activeAbort = null;
				}
			}
		}
	}

	watch(
		[artistName, includeFanart, apiOriginRef],
		() => {
			void load();
		},
		{ immediate: true }
	);

	if (getCurrentScope()) {
		onScopeDispose(() => {
			if (activeAbort) {
				activeAbort.abort();
				activeAbort = null;
			}
		});
	}

	const profileUrl = computed(() => pickArtistProfileUrl(result.value, preferredSize.value));

	const backdropUrl = computed(() => {
		if (!result.value || !result.value.found) return null;
		const candidates = [
			result.value.backdrop_url,
			result.value.fanart_url,
			result.value.banner_url,
			result.value.sizes?.xl,
			result.value.profile_url,
			result.value.sizes?.big,
		];
		for (const url of candidates) {
			if (url && !isArtistImageUrlBroken(url)) return url;
		}
		return null;
	});

	function onImageError() {
		markArtistImageUrlBroken(backdropUrl.value);
		markArtistImageUrlBroken(profileUrl.value);
	}

	return {
		profileUrl,
		backdropUrl,
		isLoading,
		onImageError,
	};
}
