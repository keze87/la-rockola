import { _startLocalPlayer, _stopLocalPlayer, applyRemoteSeek } from './useLocalPlayback';
import { applyServerState } from './applyServerState';
import { registerSocketReconnectHandler } from './connectionActions';
import { useToasts } from './useToasts';
import { ensureLocalAndroidServerAlive, isNativeAndroidHost } from '../useAndroidHost';
import { getWsUrl, useApi } from '../useApi';
import { connectionState, isHostMode } from '../../stores/useServerConnectionStore';
import { useWebSocket } from '@vueuse/core';
import { closeSocketHandle, currentTrackPath, isSocketConnected, listenLocally, setWsSend } from './state';
import type { PlayerState } from '../../types';

export { applyServerState };

const LOCAL_HOST_DISCONNECT_TOAST_DELAY_MS = 5000;

let socketGeneration = 0;
let socketRequested = false;
let activeCloseHandle: (() => void) | null = null;
let disconnectToastTimer: ReturnType<typeof setTimeout> | null = null;
let stateSyncInFlight: Promise<boolean> | null = null;

function clearDisconnectToastTimer(): void {
	if (disconnectToastTimer !== null) {
		clearTimeout(disconnectToastTimer);
		disconnectToastTimer = null;
	}
}

export async function syncStateFromServer(): Promise<boolean> {
	if (stateSyncInFlight) return stateSyncInFlight;
	stateSyncInFlight = (async () => {
		try {
			const res = await useApi().getState();
			if (res?.status === 'ok' && res.state) {
				applyServerState(res.state);
				return true;
			}
			return false;
		} catch {
			return false;
		} finally {
			stateSyncInFlight = null;
		}
	})();
	return stateSyncInFlight;
}

export function useSocket() {
	const { showToast } = useToasts();

	function disconnectWebSocket(): void {
		socketRequested = false;
		socketGeneration += 1;
		clearDisconnectToastTimer();
		const closeFn = activeCloseHandle;
		activeCloseHandle = null;
		closeFn?.();
		closeSocketHandle();
		connectionState.value = 'disconnected';
	}

	function reconnectWebSocket(opts?: { onlyIfActive?: boolean }): void {
		const shouldReconnect = !opts?.onlyIfActive || socketRequested;
		// Siempre invalidamos la generación y cerramos el handle previo aunque estuviera reconnecting
		disconnectWebSocket();
		if (shouldReconnect) {
			connectWebSocket();
		}
	}

	function connectWebSocket(): void {
		socketRequested = true;
		// Evitamos abrir múltiples conexiones si ya está instanciado
		if (isSocketConnected()) return;

		const gen = ++socketGeneration;
		let intentionallyClosed = false;
		let consecutiveDisconnects = 0;
		const wsUrl = getWsUrl('/ws');
		connectionState.value = 'connecting';

		// VueUse se encarga del auto-reconnect, backoff exponencial y limpieza
		const { send, close } = useWebSocket(wsUrl, {
			autoReconnect: {
				retries: () => !intentionallyClosed && gen === socketGeneration,
				delay: (retryCount) => Math.min(1000 * Math.pow(2, retryCount), 30000),
			},
			heartbeat: {
				message: JSON.stringify({ type: 'ping' }),
				responseMessage: JSON.stringify({ type: 'pong' }),
				pongTimeout: 5000,
			},

			onConnected() {
				if (intentionallyClosed || gen !== socketGeneration) return;
				consecutiveDisconnects = 0;
				clearDisconnectToastTimer();
				connectionState.value = 'connected';
				if (listenLocally.value) {
					send(JSON.stringify({ type: 'local_player_claim' }));
				}
			},

			onDisconnected() {
				if (intentionallyClosed || gen !== socketGeneration) return;
				consecutiveDisconnects += 1;
				connectionState.value = 'reconnecting';
				const isLocalAndroidHost = isNativeAndroidHost() && isHostMode.value;
				if (isLocalAndroidHost) {
					if (disconnectToastTimer === null) {
						disconnectToastTimer = setTimeout(() => {
							disconnectToastTimer = null;
							if (
								!intentionallyClosed &&
								gen === socketGeneration &&
								connectionState.value === 'reconnecting'
							) {
								showToast('Se cortó la señal. Reconectando...', 'warning');
							}
						}, LOCAL_HOST_DISCONNECT_TOAST_DELAY_MS);
					}
					if (consecutiveDisconnects >= 2) {
						void ensureLocalAndroidServerAlive();
					}
				} else {
					showToast('Se cortó la señal. Reconectando...', 'warning');
				}
			},

			onMessage(_ws, event) {
				if (intentionallyClosed || gen !== socketGeneration) return;
				try {
					const data = JSON.parse(event.data);

					if (data.type === 'pong') {
						return;
					}

					// Eventos de lógica del reproductor local
					if (data.type === 'local_player_seek') {
						// Otro cliente mandó un seek — lo aplicamos al <audio> local
						applyRemoteSeek(data);
						return;
					}

					if (data.type === 'local_player_claim_result') {
						if (data.ok) {
							// El servidor aceptó nuestro rol — arrancar el reproductor local (el servidor silencia MPV directamente)
							if (currentTrackPath.value) {
								_startLocalPlayer(currentTrackPath.value);
							}
						} else {
							// Otro cliente ya está reproduciendo — revertir el toggle
							listenLocally.value = false;
							showToast('Otro cliente ya está reproduciendo localmente.', 'warning');
						}
						return;
					}

					if (data.type === 'local_player_evicted') {
						// El servidor nos desalojó porque otro cliente tomó el control o se pidió volver a los parlantes
						listenLocally.value = false;
						_stopLocalPlayer();
						const msg =
							data.reason === 'replaced'
								? 'La reproducción local pasó a otro dispositivo.'
								: 'La música volvió a los parlantes del servidor.';
						showToast(msg, 'warning');
						return;
					}

					if (data.type === 'state_update') {
						applyServerState(data as PlayerState);
					}
				} catch (e) {
					console.error('¡Se rompió el JSON que mandó el server, fiera!', e);
				}
			},
		});

		const closeThisSocket = () => {
			intentionallyClosed = true;
			close(1000, 'server_switch');
		};
		activeCloseHandle = closeThisSocket;
		setWsSend(send, closeThisSocket);
	}

	registerSocketReconnectHandler(reconnectWebSocket);

	return { connectWebSocket, disconnectWebSocket, reconnectWebSocket, syncStateFromServer };
}
