import { computed } from 'vue';
import { useFullscreen } from '@vueuse/core';
import { isAndroidFullscreen, isNativeAndroidHost, toggleAndroidFullscreen } from './useAndroidHost';

const { isFullscreen: isWebFullscreen, toggle: toggleWebFullscreen } = useFullscreen();

export const isFullRockola = computed<boolean>(() => {
	// Leemos ambos refs siempre para mantener las dependencias reactivas incluso si cambia el entorno en tests
	const androidFull = isAndroidFullscreen.value;
	const webFull = isWebFullscreen.value;
	return isNativeAndroidHost() ? androidFull : webFull;
});

export async function toggleFullRockola(): Promise<boolean> {
	if (isNativeAndroidHost()) {
		return toggleAndroidFullscreen();
	}
	await toggleWebFullscreen();
	return isWebFullscreen.value;
}

export function useFullRockola() {
	return {
		isFullRockola,
		toggleFullRockola,
	};
}
