<script setup lang="ts">
	import { computed, onMounted, ref } from 'vue';
	import { usePlayer } from '../composables/usePlayer';
	import { usePullToRefresh } from '../composables/usePullToRefresh';
	import { useTrackListSwipe } from '../composables/useTrackListSwipe';
	import { restoreTabScroll, saveTabScrollDebounced } from '../composables/useUiPersistence';
	import RewindModal from './RewindModal.vue';
	import SwipeLibraryRow from './ui/SwipeLibraryRow.vue';

	const {
		currentTrackPath,
		favorites,
		getTrackInfo,
		handleLibraryClick,
		handleScroll,
		haptic,
		historyState,
		isPaused,
		isScanning,
		loadLibrary,
		queueIndex,
		topPlayedState,
	} = usePlayer();

	const sectionRef = ref<HTMLElement | null>(null);
	const isRewindOpen = ref(false);
	const currentYear = new Date().getFullYear();

	const historyPathsSet = computed(() => new Set(historyState.value));

	const {
		swipeOffsets,
		trackTouchStart: topTouchStart,
		trackTouchMove: topTouchMove,
		trackTouchEnd: topTouchEnd,
		cancelTrackTouch: cancelTopTouch,
	} = useTrackListSwipe({ showQueueToast: false });

	const {
		pullThreshold: PULL_THRESHOLD,
		pullDistance,
		pullProgress,
		onPullTouchStart,
		onPullTouchMove,
		onPullTouchEnd,
		resetPull,
	} = usePullToRefresh({
		canRefresh: () => !isScanning.value,
		onThresholdCrossed: () => haptic('tick'),
		onHaptic: haptic,
		onRefresh: () => loadLibrary(false),
	});

	function onTabScroll(e: Event) {
		cancelTopTouch();
		const target = e.target as HTMLElement;
		if (target) {
			handleScroll(target.scrollTop);
			saveTabScrollDebounced('top', target.scrollTop);
		}
	}

	onMounted(() => {
		const savedTop = restoreTabScroll('top');
		if (savedTop > 0 && sectionRef.value) {
			sectionRef.value.scrollTop = savedTop;
		}
	});
</script>

<template>
	<section
		ref="sectionRef"
		v-bind="{ 'data-tab-panel': 'top' }"
		class="tab-content h-full overflow-y-auto bg-[var(--bg-canvas)] pt-2"
		@scroll.passive="onTabScroll"
		@touchstart.passive="onPullTouchStart"
		@touchmove="onPullTouchMove"
		@touchend="onPullTouchEnd"
		@touchcancel="resetPull"
	>
		<!-- Indicador pull-to-refresh circular estilo Material -->
		<div
			v-if="pullDistance > 0"
			class="mb-2 flex items-center justify-center overflow-hidden transition-[height] duration-150"
			:style="{ height: pullDistance + 'px' }"
		>
			<div
				class="flex h-10 w-10 items-center justify-center rounded-full border border-[var(--hairline)] bg-[var(--bg-elevated)] shadow-lg"
				:style="{ opacity: Math.max(0.35, pullProgress) }"
			>
				<svg
					viewBox="0 0 24 24"
					class="h-5 w-5 text-[var(--accent-primary)]"
					:class="{ 'material-ptr-spin': pullDistance >= PULL_THRESHOLD }"
					:style="
						pullDistance < PULL_THRESHOLD
							? { transform: `rotate(${Math.round(pullProgress * 270)}deg)` }
							: undefined
					"
					aria-hidden="true"
				>
					<circle
						cx="12"
						cy="12"
						r="9"
						fill="none"
						stroke="currentColor"
						stroke-width="2.5"
						stroke-linecap="round"
						:stroke-dasharray="56"
						:stroke-dashoffset="Math.round(56 * (1 - Math.max(0.2, pullProgress * 0.8)))"
					/>
				</svg>
			</div>
		</div>

		<!-- Acceso al Rewind anual de La Rockola -->
		<div class="px-4 pt-3 pb-3">
			<button
				type="button"
				v-bind="{ 'data-testid': 'open-rewind-btn' }"
				class="tap-feedback flex w-full cursor-pointer items-center justify-between gap-3 rounded-2xl border border-[var(--accent-primary)]/30 bg-[linear-gradient(135deg,rgba(232,126,36,0.22)_0%,rgba(28,22,18,0.95)_100%)] px-4 py-3 text-left shadow-sm transition-transform active:scale-[0.99]"
				@click="isRewindOpen = true"
			>
				<div class="flex min-w-0 items-center gap-3">
					<span
						class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-primary)] text-[#120e0b] shadow"
					>
						<i class="material-icons !text-[22px]">auto_awesome</i>
					</span>
					<div class="min-w-0">
						<div class="truncate text-sm font-extrabold text-[var(--text-primary)]">
							Rewind {{ currentYear }} · Tu año en La Rockola
						</div>
						<div class="truncate text-xs text-[var(--text-secondary)]">
							Artistas y temazos más escuchados desde el 1° de enero
						</div>
					</div>
				</div>
				<i class="material-icons shrink-0 !text-xl text-[var(--accent-primary)]">play_circle_filled</i>
			</button>
		</div>

		<ul v-if="topPlayedState.length > 0" class="flex flex-col">
			<SwipeLibraryRow
				v-for="(t, i) in topPlayedState"
				:key="t.path"
				tag="li"
				:class="[i >= 10 ? 'deferred-row' : '']"
				:track="getTrackInfo(t.path)"
				:is-current="currentTrackPath === t.path"
				:is-paused="isPaused"
				:queue-position="queueIndex(t.path)"
				:has-played="historyPathsSet.has(t.path)"
				:is-favorite="favorites.includes(t.path)"
				:swipe-offset="swipeOffsets.get(t.path) ?? 0"
				:rank="i + 1"
				:play-count="t.count"
				@click="handleLibraryClick(getTrackInfo(t.path))"
				@touchstart="topTouchStart($event, t.path)"
				@touchmove="topTouchMove($event, t.path)"
				@touchend="topTouchEnd($event, t.path)"
				@touchcancel="cancelTopTouch(t.path)"
			/>
		</ul>
		<div v-else class="p-8 text-center font-medium text-[var(--text-secondary)]">
			Todavía no sonó nada, maestro.
		</div>

		<RewindModal :open="isRewindOpen" :year="currentYear" @close="isRewindOpen = false" />
	</section>
</template>
