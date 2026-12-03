import { ref, computed, toValue, watch, type MaybeRefOrGetter } from 'vue';
import { apiOriginRef, apiUrl } from './useApi';
import { isNativeAndroidHost } from './useAndroidHost';
import type { Track } from '../types';

// Caché global compartida en toda la app para portadas fallidas, con TTL para reintentar errores transitorios
const BROKEN_COVER_RETRY_TTL_MS = 15_000;
const brokenCoversCache = ref<Map<string, number>>(new Map());

watch(apiOriginRef, () => {
	// Al conectarse o cambiar de origen (p. ej. tras el snapshot inicial), reintentar portadas
	brokenCoversCache.value.clear();
});

export interface UseCoverOptions {
	size?: MaybeRefOrGetter<number | null | undefined>;
}

export function useCover(trackOrPath: MaybeRefOrGetter<Track | string | null>, options?: UseCoverOptions) {
	const path = computed(() => {
		const t = toValue(trackOrPath);
		return typeof t === 'string' ? t : t?.path;
	});

	const coverUrl = computed(() => {
		const currentPath = path.value;

		if (!currentPath || currentPath.startsWith('http')) return null;

		// En Android nativo durante el snapshot local todavía no hay origen de servidor
		if (isNativeAndroidHost() && !apiOriginRef.value) return null;

		const failedUntil = brokenCoversCache.value.get(currentPath);
		if (failedUntil !== undefined && failedUntil > Date.now()) return null;

		const sizeVal = options?.size !== undefined ? toValue(options.size) : undefined;
		const query =
			sizeVal && sizeVal > 0
				? `/cover?path=${encodeURIComponent(currentPath)}&size=${sizeVal}`
				: `/cover?path=${encodeURIComponent(currentPath)}`;

		return apiUrl(query);
	});

	function onCoverError() {
		if (path.value) {
			brokenCoversCache.value.set(path.value, Date.now() + BROKEN_COVER_RETRY_TTL_MS);
		}
	}

	return { coverUrl, onCoverError };
}
