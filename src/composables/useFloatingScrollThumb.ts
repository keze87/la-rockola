import { onUnmounted, ref } from 'vue';

export function useFloatingScrollThumb(options?: { trackTopPadding?: number; trackBottomPadding?: number }) {
	const trackTopPadding = options?.trackTopPadding ?? 110;
	const trackBottomPadding = options?.trackBottomPadding ?? 84;

	const thumbRef = ref<HTMLElement | null>(null);
	let hideTimer: ReturnType<typeof setTimeout> | null = null;
	let rafId: number | null = null;
	let pendingTarget: HTMLElement | null = null;

	function applyThumbFrame() {
		rafId = null;
		const el = thumbRef.value;
		const target = pendingTarget;
		if (!el || !target) {
			if (el) el.style.opacity = '0';
			return;
		}

		const { scrollTop, clientHeight, scrollHeight } = target;
		if (scrollHeight <= clientHeight || clientHeight <= 0) {
			el.style.opacity = '0';
			return;
		}

		const usableTrack = Math.max(40, clientHeight - trackTopPadding - trackBottomPadding);
		const ratio = clientHeight / scrollHeight;
		const h = Math.max(28, Math.round(usableTrack * ratio));
		const maxScroll = scrollHeight - clientHeight;
		const progress = maxScroll > 0 ? Math.min(1, Math.max(0, scrollTop / maxScroll)) : 0;
		const top = Math.round(trackTopPadding + progress * (usableTrack - h));

		el.style.height = `${h}px`;
		el.style.transform = `translate3d(0, ${top}px, 0)`;
		el.style.opacity = '1';

		if (hideTimer !== null) clearTimeout(hideTimer);
		hideTimer = setTimeout(() => {
			hideTimer = null;
			if (thumbRef.value) thumbRef.value.style.opacity = '0';
		}, 900);
	}

	function updateThumb(target: HTMLElement) {
		pendingTarget = target;
		if (rafId !== null) return;
		if (typeof requestAnimationFrame === 'function') {
			rafId = requestAnimationFrame(applyThumbFrame);
		} else {
			applyThumbFrame();
		}
	}

	onUnmounted(() => {
		if (rafId !== null && typeof cancelAnimationFrame === 'function') {
			cancelAnimationFrame(rafId);
			rafId = null;
		}
		if (hideTimer !== null) {
			clearTimeout(hideTimer);
			hideTimer = null;
		}
		pendingTarget = null;
	});

	return {
		thumbRef,
		updateThumb,
	};
}
