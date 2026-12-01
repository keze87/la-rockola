import { onMounted, onUnmounted, ref, watch, type Ref } from 'vue';

// Observer compartido a nivel de módulo para no crear miles de IntersectionObservers por fila
const observerCallbacks = new WeakMap<Element, (visible: boolean) => void>();
let sharedObserver: IntersectionObserver | null = null;
let sharedObserverCtor: typeof IntersectionObserver | null = null;

function getSharedObserver(): IntersectionObserver | null {
	if (typeof IntersectionObserver === 'undefined') return null;
	if (!sharedObserver || sharedObserverCtor !== IntersectionObserver) {
		sharedObserverCtor = IntersectionObserver;
		sharedObserver = new IntersectionObserver(
			(entries) => {
				for (const entry of entries) {
					const cb = observerCallbacks.get(entry.target);
					cb?.(entry.isIntersecting);
				}
			},
			{ rootMargin: '250px 0px', threshold: 0 }
		);
	}
	return sharedObserver;
}

export function useViewportVisibility(
	targetRef: Ref<HTMLElement | null>,
	options?: { enabled?: () => boolean; settleMs?: number }
) {
	const enabledFn = options?.enabled ?? (() => true);
	const settleMs = options?.settleMs ?? 40;
	const isVisible = ref(!enabledFn());
	let observedEl: Element | null = null;
	let settleTimer: ReturnType<typeof setTimeout> | null = null;

	function clearTimer() {
		if (settleTimer !== null) {
			clearTimeout(settleTimer);
			settleTimer = null;
		}
	}

	function teardown() {
		clearTimer();
		if (observedEl) {
			observerCallbacks.delete(observedEl);
			sharedObserver?.unobserve(observedEl);
			observedEl = null;
		}
	}

	function setup() {
		teardown();
		if (!enabledFn()) {
			isVisible.value = true;
			return;
		}
		const obs = getSharedObserver();
		const el = targetRef.value;
		if (!obs || !el) {
			isVisible.value = true;
			return;
		}
		isVisible.value = false;
		observedEl = el;
		observerCallbacks.set(el, (visible: boolean) => {
			if (visible) {
				if (isVisible.value) return;
				clearTimer();
				if (settleMs <= 0) {
					isVisible.value = true;
				} else {
					settleTimer = setTimeout(() => {
						settleTimer = null;
						isVisible.value = true;
					}, settleMs);
				}
			} else {
				clearTimer();
				isVisible.value = false;
			}
		});
		obs.observe(el);
	}

	watch(enabledFn, () => {
		setup();
	});

	onMounted(() => {
		setup();
	});

	onUnmounted(() => {
		teardown();
	});

	return { isVisible };
}
