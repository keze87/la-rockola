<script setup lang="ts">
	import LibraryRow from './LibraryRow.vue';
	import type { Track } from '../../types';

	const props = withDefaults(
		defineProps<{
			track: Track;
			isCurrent: boolean;
			isPaused: boolean;
			queuePosition: number;
			hasPlayed?: boolean;
			isFavorite?: boolean;
			swipeOffset?: number;
			rank?: number | null;
			playCount?: number | null;
			lazyCover?: boolean;
			contextSource?: string;
			index?: number | null;
			tag?: 'div' | 'li';
		}>(),
		{
			hasPlayed: false,
			isFavorite: false,
			swipeOffset: 0,
			rank: null,
			playCount: null,
			lazyCover: false,
			contextSource: 'library',
			index: null,
			tag: 'div',
		}
	);

	const emit = defineEmits<{
		(e: 'click', track: Track): void;
		(e: 'touchstart', ev: TouchEvent): void;
		(e: 'touchmove', ev: TouchEvent): void;
		(e: 'touchend', ev: TouchEvent): void;
		(e: 'touchcancel'): void;
	}>();
</script>

<template>
	<component
		:is="props.tag"
		class="relative h-[72px] overflow-hidden select-none"
		@click="emit('click', props.track)"
	>
		<!-- Fondo fijo estilo Gmail revelado detrás de la fila al deslizar -->
		<div
			v-if="props.swipeOffset !== 0"
			class="pointer-events-none absolute inset-0 flex items-center justify-between bg-[var(--bg-elevated)] px-5"
			aria-hidden="true"
		>
			<div class="flex items-center">
				<span
					v-if="props.swipeOffset > 0"
					:class="[
						'swipe-favorite-indicator inline-flex h-10 w-10 items-center justify-center rounded-full transition-all duration-150',
						props.swipeOffset >= 80
							? 'swipe-favorite-ready scale-110 bg-[var(--accent-primary)] text-[#120e0b] shadow-sm'
							: 'scale-90 bg-[var(--bg-surface)] text-[var(--text-secondary)]',
					]"
				>
					<i class="material-icons !text-[20px]">
						{{ props.isFavorite ? 'heart_broken' : 'favorite' }}
					</i>
				</span>
			</div>
			<div class="flex items-center">
				<span
					v-if="props.swipeOffset < 0"
					:class="[
						'inline-flex h-10 w-10 items-center justify-center rounded-full transition-all duration-150',
						props.queuePosition !== -1
							? [
									'swipe-queue-remove-indicator',
									props.swipeOffset <= -80
										? 'swipe-queue-remove-ready scale-110 bg-[var(--accent-danger)] text-[#120e0b] shadow-sm'
										: 'scale-90 bg-[var(--bg-surface)] text-[var(--text-secondary)]',
								]
							: [
									'swipe-next-indicator',
									props.swipeOffset <= -80
										? 'swipe-next-ready scale-110 bg-[var(--accent-primary)] text-[#120e0b] shadow-sm'
										: 'scale-90 bg-[var(--bg-surface)] text-[var(--text-secondary)]',
								],
					]"
				>
					<i class="material-icons !text-[20px]">
						{{ props.queuePosition !== -1 ? 'delete' : 'playlist_play' }}
					</i>
				</span>
			</div>
		</div>

		<LibraryRow
			class="library-swipe-row bg-[var(--bg-canvas)]"
			:track="props.track"
			:is-current="props.isCurrent"
			:is-paused="props.isPaused"
			:queue-position="props.queuePosition"
			:has-played="props.hasPlayed"
			:rank="props.rank"
			:play-count="props.playCount"
			:context-source="props.contextSource"
			:index="props.index"
			:context-menu-only="true"
			:lazy-cover="props.lazyCover"
			:style="
				props.swipeOffset !== 0
					? {
							transform: `translateX(${props.swipeOffset}px)`,
							transition: 'none',
						}
					: undefined
			"
			@touchstart.passive="emit('touchstart', $event)"
			@touchmove.passive="emit('touchmove', $event)"
			@touchend="emit('touchend', $event)"
			@touchcancel="emit('touchcancel')"
		/>
	</component>
</template>
