// Composable compartido para el deslizamiento y menú contextual de filas en Biblioteca y TOPS.

import { useContextMenu } from './useContextMenu';
import { usePlaybackControls } from './usePlaybackControls';
import { usePlayer } from './usePlayer';
import { useRowSwipe } from './useRowSwipe';

export interface UseTrackListSwipeOptions {
	showQueueToast?: boolean;
	contextSource?: string;
}

export function useTrackListSwipe(options: UseTrackListSwipeOptions = {}) {
	const { showQueueToast = false, contextSource = 'library' } = options;
	const { getTrackInfo, haptic, queueIndex, toggleFavorite, toggleQueue } = usePlayer();
	const { openCtxMenu } = useContextMenu();
	const { insertQueueItem } = usePlaybackControls();

	const {
		swipeOffsets,
		touchStart: trackTouchStart,
		touchMove: trackTouchMove,
		touchEnd: trackTouchEnd,
		cancelTouch: cancelTrackTouch,
	} = useRowSwipe<string>({
		haptic,
		onLongPress: (e, path) => {
			openCtxMenu(e, getTrackInfo(path), contextSource, null);
		},
		onSwipeLeft: async (path) => {
			if (queueIndex(path) !== -1) {
				await toggleQueue(path, showQueueToast);
			} else {
				await insertQueueItem(path, 0);
			}
		},
		onSwipeRight: async (path) => {
			await toggleFavorite(path);
		},
	});

	return {
		swipeOffsets,
		trackTouchStart,
		trackTouchMove,
		trackTouchEnd,
		cancelTrackTouch,
	};
}
