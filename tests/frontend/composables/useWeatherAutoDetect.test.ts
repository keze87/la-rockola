import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
	AUTO_DETECT_WEATHER_STORAGE_KEY,
	autoDetectWeatherLocation,
	setAutoDetectWeatherLocation,
	syncWeatherLocationOnStartup,
} from '@/composables/useWeatherAutoDetect';
import * as androidHost from '@/composables/useAndroidHost';

describe('useWeatherAutoDetect', () => {
	beforeEach(() => {
		localStorage.clear();
		setAutoDetectWeatherLocation(false);
		vi.restoreAllMocks();
	});

	it('persiste el estado del toggle en localStorage', () => {
		expect(autoDetectWeatherLocation.value).toBe(false);
		setAutoDetectWeatherLocation(true);
		expect(autoDetectWeatherLocation.value).toBe(true);
		expect(localStorage.getItem(AUTO_DETECT_WEATHER_STORAGE_KEY)).toBe('true');

		setAutoDetectWeatherLocation(false);
		expect(autoDetectWeatherLocation.value).toBe(false);
		expect(localStorage.getItem(AUTO_DETECT_WEATHER_STORAGE_KEY)).toBe('false');
	});

	it('no consulta geolocalización al iniciar si el toggle está apagado', async () => {
		const spy = vi.spyOn(androidHost, 'isNativeAndroidHost').mockReturnValue(true);
		const locSpy = vi.spyOn(androidHost, 'getNativeAndroidLocation');
		const setLoc = vi.fn().mockResolvedValue(undefined);

		const updated = await syncWeatherLocationOnStartup(setLoc, '-31.4201,-64.1888');
		expect(updated).toBe(false);
		expect(locSpy).not.toHaveBeenCalled();
		expect(setLoc).not.toHaveBeenCalled();
		spy.mockRestore();
	});

	it('actualiza la ciudad al iniciar cuando el toggle está prendido y omite si ya coincide', async () => {
		setAutoDetectWeatherLocation(true);
		vi.spyOn(androidHost, 'isNativeAndroidHost').mockReturnValue(true);
		vi.spyOn(androidHost, 'getNativeAndroidLocation').mockResolvedValue({
			latitude: -34.603722,
			longitude: -58.381592,
		});
		const setLoc = vi.fn().mockResolvedValue(undefined);

		const updated = await syncWeatherLocationOnStartup(setLoc, '-31.4201,-64.1888');
		expect(updated).toBe(true);
		expect(setLoc).toHaveBeenCalledWith('-34.6037,-58.3816');

		// Si ya tiene las mismas coordenadas, no dispara otro comando
		setLoc.mockClear();
		const skipped = await syncWeatherLocationOnStartup(setLoc, '-34.6037,-58.3816');
		expect(skipped).toBe(false);
		expect(setLoc).not.toHaveBeenCalled();
	});

	it('degrada sin romper el arranque si falla la geolocalización', async () => {
		setAutoDetectWeatherLocation(true);
		vi.spyOn(androidHost, 'isNativeAndroidHost').mockReturnValue(true);
		vi.spyOn(androidHost, 'getNativeAndroidLocation').mockRejectedValue(new Error('GPS apagado'));
		const setLoc = vi.fn().mockResolvedValue(undefined);

		const updated = await syncWeatherLocationOnStartup(setLoc, '-31.4201,-64.1888');
		expect(updated).toBe(false);
		expect(setLoc).not.toHaveBeenCalled();
	});
});
