// Composable para detectar automáticamente la ubicación del clima radial al iniciar la app.

import { ref } from 'vue';
import { getNativeAndroidLocation, isNativeAndroidHost } from './useAndroidHost';

export const AUTO_DETECT_WEATHER_STORAGE_KEY = 'rockola_auto_detect_location_v1';

function readStoredAutoDetect(): boolean {
	if (typeof localStorage === 'undefined') return false;
	try {
		return localStorage.getItem(AUTO_DETECT_WEATHER_STORAGE_KEY) === 'true';
	} catch {
		return false;
	}
}

export const autoDetectWeatherLocation = ref<boolean>(readStoredAutoDetect());

/** Guarda la preferencia de detección automática de ubicación en el dispositivo. */
export function setAutoDetectWeatherLocation(enabled: boolean): void {
	autoDetectWeatherLocation.value = enabled;
	if (typeof localStorage === 'undefined') return;
	try {
		localStorage.setItem(AUTO_DETECT_WEATHER_STORAGE_KEY, enabled ? 'true' : 'false');
	} catch {
		// Ignorar errores de acceso restringido en localStorage
	}
}

/** Obtiene las coordenadas actuales usando el bridge nativo en Android o Web Geolocation. */
export async function detectCurrentCoordinates(): Promise<{ latitude: number; longitude: number }> {
	if (isNativeAndroidHost()) {
		return getNativeAndroidLocation();
	}
	if (typeof navigator === 'undefined' || !navigator.geolocation) {
		throw new Error('Tu navegador no soporta geolocalización, fiera.');
	}
	return new Promise((resolve, reject) => {
		navigator.geolocation.getCurrentPosition(
			(pos) => {
				resolve({
					latitude: pos.coords.latitude,
					longitude: pos.coords.longitude,
				});
			},
			() => {
				reject(new Error('No pudimos acceder a tu ubicación, revisá los permisos.'));
			},
			{ enableHighAccuracy: true, timeout: 10000 }
		);
	});
}

/** Formatea latitud y longitud al formato esperado por el servidor de clima. */
export function formatWeatherCoords(latitude: number, longitude: number): string {
	return `${parseFloat(latitude.toFixed(4))},${parseFloat(longitude.toFixed(4))}`;
}

/** Si el toggle está activo, actualiza la ciudad del servidor al iniciar La Rockola. */
export async function syncWeatherLocationOnStartup(
	setWeatherLocation: (location: string) => Promise<unknown>,
	currentLocation?: string
): Promise<boolean> {
	if (!autoDetectWeatherLocation.value) return false;
	try {
		const coords = await detectCurrentCoordinates();
		const formatted = formatWeatherCoords(coords.latitude, coords.longitude);
		if (currentLocation && currentLocation.trim() === formatted) {
			return false;
		}
		await setWeatherLocation(formatted);
		return true;
	} catch {
		// En arranque automático degradamos en silencio para no molestar con toasts
		return false;
	}
}
