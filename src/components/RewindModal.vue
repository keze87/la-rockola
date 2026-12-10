<script setup lang="ts">
	import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
	import { useApi } from '../composables/useApi';
	import {
		fetchArtistImage,
		markArtistResultBroken,
		pickArtistProfileUrl,
		type ArtistImageResult,
	} from '../composables/useArtistImage';
	import { useRewindMedley } from '../composables/useRewindMedley';
	import { registerOpenModal, unregisterOpenModal } from '../stores/useUiStore';
	import CoverImage from './ui/CoverImage.vue';
	import type { RewindData } from '../types';

	const MONTH_NAMES = [
		'Enero',
		'Febrero',
		'Marzo',
		'Abril',
		'Mayo',
		'Junio',
		'Julio',
		'Agosto',
		'Septiembre',
		'Octubre',
		'Noviembre',
		'Diciembre',
	] as const;

	const TOTAL_SLIDES = 5;

	const props = withDefaults(
		defineProps<{
			open: boolean;
			year?: number;
		}>(),
		{
			year: () => new Date().getFullYear(),
		}
	);

	const emit = defineEmits<{
		(e: 'close'): void;
	}>();

	const api = useApi();
	const dialogRef = ref<HTMLDialogElement | null>(null);
	const isLoading = ref(false);
	const errorMessage = ref('');
	const rewindData = ref<RewindData | null>(null);
	const activeSlide = ref(0);
	const isActive = computed(() => props.open);
	const artistImagesMap = ref<Record<string, ArtistImageResult>>({});
	let artistImagesAbort: AbortController | null = null;

	const topTracksList = computed(() => rewindData.value?.top_tracks ?? []);
	const topArtistsList = computed(() => rewindData.value?.top_artists ?? []);
	const hasContent = computed(() => (rewindData.value?.total_plays ?? 0) > 0);
	const maxArtistPlays = computed(() => Math.max(1, topArtistsList.value[0]?.play_count ?? 1));

	function getArtistPhotoUrl(artistName: string, preferredSize: 'medium' | 'xl'): string | null {
		return pickArtistProfileUrl(artistImagesMap.value[artistName] ?? null, preferredSize);
	}

	const topArtistHeroUrl = computed(() => {
		const hero = topArtistsList.value[0];
		return hero ? getArtistPhotoUrl(hero.artist, 'xl') : null;
	});

	async function loadTopArtistImages() {
		if (artistImagesAbort) {
			artistImagesAbort.abort();
			artistImagesAbort = null;
		}
		const artists = topArtistsList.value.slice(0, 5);
		if (!artists.length) return;

		const controller = new AbortController();
		artistImagesAbort = controller;

		await Promise.all(
			artists.map(async (item) => {
				try {
					const data = await fetchArtistImage(item.artist, {
						includeFanart: false,
						signal: controller.signal,
					});
					if (data && !controller.signal.aborted) {
						artistImagesMap.value = {
							...artistImagesMap.value,
							[item.artist]: data,
						};
					}
				} catch {
					// Fallback silencioso a CoverImage del tema
				}
			})
		);
	}
	const peakMonthName = computed(() => {
		const month = rewindData.value?.peak_month?.month;
		if (!month || month < 1 || month > 12) return 'Todo el año';
		return MONTH_NAMES[month - 1];
	});

	const {
		audioRef,
		audioSrc,
		currentTrack: medleyTrack,
		isEnabled: isMedleyEnabled,
		isPlaying: isMedleyPlaying,
		jumpToTrack,
		onAudioEnded,
		onAudioError,
		onLoadedMetadata,
		stopMedley,
		toggleMedley,
	} = useRewindMedley(topTracksList, isActive);

	async function loadRewind() {
		isLoading.value = true;
		errorMessage.value = '';
		try {
			const res = await api.getRewind(props.year);
			rewindData.value = res.data ?? null;
			if (rewindData.value?.top_artists?.length) {
				void loadTopArtistImages();
			}
		} catch (err) {
			console.error('Error cargando Rewind anual:', err);
			errorMessage.value = 'Se cortó la transmisión cargando tu Rewind.';
		} finally {
			isLoading.value = false;
		}
	}

	function nextSlide() {
		if (activeSlide.value < TOTAL_SLIDES - 1) {
			activeSlide.value += 1;
		}
	}

	function prevSlide() {
		if (activeSlide.value > 0) {
			activeSlide.value -= 1;
		}
	}

	function goToSlide(index: number) {
		if (index >= 0 && index < TOTAL_SLIDES) {
			activeSlide.value = index;
		}
	}

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'ArrowRight') {
			e.preventDefault();
			nextSlide();
		} else if (e.key === 'ArrowLeft') {
			e.preventDefault();
			prevSlide();
		}
	}

	let swipeStartX = 0;
	function onTouchStart(e: TouchEvent) {
		swipeStartX = e.changedTouches[0]?.screenX ?? 0;
	}

	function onTouchEnd(e: TouchEvent) {
		const endX = e.changedTouches[0]?.screenX ?? swipeStartX;
		const delta = endX - swipeStartX;
		if (delta <= -45) nextSlide();
		else if (delta >= 45) prevSlide();
	}

	function handleClose() {
		stopMedley();
		unregisterOpenModal('rewind-modal');
		if (dialogRef.value?.open) {
			dialogRef.value.close();
		}
		emit('close');
	}

	function onDialogClose() {
		stopMedley();
		unregisterOpenModal('rewind-modal');
		emit('close');
	}

	// Fallback de light-dismiss para navegadores/WebViews sin soporte de closedby="any"
	let pressedOutside = false;
	function isOutsideDialog(e: PointerEvent, dialog: HTMLDialogElement): boolean {
		const r = dialog.getBoundingClientRect();
		return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
	}

	function onPointerDown(e: PointerEvent) {
		if (!dialogRef.value || 'closedBy' in HTMLDialogElement.prototype) return;
		pressedOutside = isOutsideDialog(e, dialogRef.value);
	}

	function onPointerUp(e: PointerEvent) {
		if (!dialogRef.value || 'closedBy' in HTMLDialogElement.prototype) return;
		if (pressedOutside && isOutsideDialog(e, dialogRef.value)) {
			handleClose();
		}
		pressedOutside = false;
	}

	function openDialogAndFetch() {
		activeSlide.value = 0;
		const dlg = dialogRef.value;
		if (dlg && !dlg.open) {
			dlg.showModal();
		}
		registerOpenModal('rewind-modal', handleClose);
		void loadRewind();
	}

	watch(
		() => props.open,
		(nowOpen) => {
			if (nowOpen) {
				openDialogAndFetch();
			} else {
				stopMedley();
				unregisterOpenModal('rewind-modal');
				if (dialogRef.value?.open) {
					dialogRef.value.close();
				}
			}
		}
	);

	onMounted(() => {
		if (props.open) {
			openDialogAndFetch();
		}
	});

	onBeforeUnmount(() => {
		if (artistImagesAbort) {
			artistImagesAbort.abort();
			artistImagesAbort = null;
		}
		stopMedley();
		unregisterOpenModal('rewind-modal');
	});
</script>

<template>
	<dialog
		ref="dialogRef"
		v-bind="{ 'data-testid': 'rewind-dialog', closedby: 'any' }"
		aria-labelledby="rewind-title"
		class="rewind-dialog m-auto w-[min(94vw,430px)] overflow-hidden rounded-[28px] border border-white/15 bg-[#120e0b] p-0 text-[var(--text-primary)] shadow-2xl"
		@close="onDialogClose"
		@keydown="handleKeydown"
		@pointerdown="onPointerDown"
		@pointerup="onPointerUp"
	>
		<!-- Audio oculto del popurrí de fondo -->
		<audio
			ref="audioRef"
			:src="audioSrc"
			preload="metadata"
			@loadedmetadata="onLoadedMetadata"
			@ended="onAudioEnded"
			@error="onAudioError"
		/>

		<div
			class="relative flex min-h-[540px] flex-col justify-between p-5"
			:class="{
				'bg-[radial-gradient(circle_at_top_right,#9a4a18_0%,#24150e_45%,#120e0b_100%)]': activeSlide === 0,
				'bg-[radial-gradient(circle_at_top_left,#7c2d12_0%,#231318_48%,#120e0b_100%)]': activeSlide === 1,
				'bg-[radial-gradient(circle_at_top_right,#0f5c4e_0%,#13201c_48%,#120e0b_100%)]': activeSlide === 2,
				'bg-[radial-gradient(circle_at_top_left,#8a3b61_0%,#21131b_48%,#120e0b_100%)]': activeSlide === 3,
				'bg-[radial-gradient(circle_at_center,#a16207_0%,#24190d_52%,#120e0b_100%)]': activeSlide === 4,
			}"
			@touchstart.passive="onTouchStart"
			@touchend="onTouchEnd"
		>
			<!-- Barra de progreso tipo Story + Popurrí + Cierre -->
			<header class="relative z-10 flex flex-col gap-3">
				<div v-if="hasContent" class="grid grid-cols-5 gap-1.5" role="tablist" aria-label="Tarjetas del Rewind">
					<button
						v-for="idx in TOTAL_SLIDES"
						:key="idx"
						type="button"
						class="h-1.5 cursor-pointer overflow-hidden rounded-full bg-white/20"
						:aria-label="`Ir a la tarjeta ${idx}`"
						@click="goToSlide(idx - 1)"
					>
						<span
							class="block h-full origin-left rounded-full bg-white transition-transform duration-200"
							:style="{
								transform: `scaleX(${idx - 1 <= activeSlide ? 1 : 0})`,
								opacity: idx - 1 === activeSlide ? 1 : idx - 1 < activeSlide ? 0.7 : 0,
							}"
						/>
					</button>
				</div>

				<div class="flex items-center justify-between gap-2">
					<button
						v-if="hasContent && medleyTrack"
						type="button"
						v-bind="{ 'data-testid': 'rewind-medley-toggle' }"
						class="inline-flex min-w-0 cursor-pointer items-center gap-2 rounded-full border border-white/15 bg-black/35 px-3 py-1.5 text-left text-xs text-white/90 transition-colors hover:bg-black/50"
						@click="toggleMedley"
					>
						<i class="material-icons !text-sm text-[var(--accent-primary)]">
							{{ isMedleyEnabled ? (isMedleyPlaying ? 'graphic_eq' : 'music_note') : 'volume_off' }}
						</i>
						<span class="truncate">
							{{ isMedleyEnabled ? `${medleyTrack.title}` : 'Popurrí en silencio' }}
						</span>
					</button>
					<span v-else class="text-xs font-semibold tracking-wider text-white/60 uppercase">
						Rewind {{ props.year }}
					</span>

					<button
						type="button"
						autofocus
						aria-label="Cerrar Rewind"
						class="inline-flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-full bg-black/35 text-white/85 transition-colors hover:bg-black/60 hover:text-white"
						@click="handleClose"
					>
						<i class="material-icons !text-lg">close</i>
					</button>
				</div>
			</header>

			<!-- Contenido central -->
			<main class="relative z-10 my-5 flex flex-1 flex-col justify-center">
				<div v-if="isLoading" class="flex flex-col items-center gap-3 py-12 text-center text-white/75">
					<i class="material-icons !text-4xl text-[var(--accent-primary)]">album</i>
					<p class="text-sm font-medium">Juntando tus temazos del {{ props.year }}...</p>
				</div>

				<div v-else-if="errorMessage" class="space-y-3 py-10 text-center">
					<p class="text-sm text-[var(--accent-danger)]">{{ errorMessage }}</p>
					<button
						type="button"
						class="cursor-pointer rounded-full bg-[var(--accent-primary)] px-4 py-2 text-xs font-bold text-[#120e0b]"
						@click="loadRewind"
					>
						Reintentar
					</button>
				</div>

				<div v-else-if="!hasContent" class="space-y-3 py-10 text-center">
					<div
						class="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-white/10 text-[var(--accent-primary)]"
					>
						<i class="material-icons !text-3xl">auto_awesome</i>
					</div>
					<h1 id="rewind-title" class="text-xl font-extrabold text-white">
						Tu Rewind {{ props.year }} todavía está arrancando
					</h1>
					<p class="text-sm leading-relaxed text-white/75">
						Todavía está arrancando el conteo desde el 1° de enero. Dale play a algunos temazos y volvé para
						descubrir tus artistas y temas favoritos del año.
					</p>
				</div>

				<!-- Slide 0: Portada -->
				<div v-else-if="activeSlide === 0 && rewindData" class="rewind-slide-enter space-y-6">
					<div class="space-y-2">
						<p class="text-xs font-bold tracking-widest text-[var(--accent-primary)] uppercase">
							Desde el 1° de enero de {{ rewindData.year }}
						</p>
						<h1 id="rewind-title" class="text-3xl leading-tight font-black text-white">
							Tu Año en La Rockola
						</h1>
						<p class="text-sm text-white/75">
							Todo lo que sonó fuerte en tus parlantes durante este {{ rewindData.year }}.
						</p>
					</div>

					<div class="grid grid-cols-2 gap-3">
						<div class="rounded-2xl border border-white/10 bg-black/30 p-4">
							<div class="text-3xl font-black text-[var(--accent-primary)] tabular-nums">
								{{ rewindData.total_plays }}
							</div>
							<div class="mt-1 text-xs font-medium text-white/70">Reproducciones</div>
						</div>
						<div class="rounded-2xl border border-white/10 bg-black/30 p-4">
							<div class="text-3xl font-black text-white tabular-nums">
								{{ rewindData.total_minutes }}
							</div>
							<div class="mt-1 text-xs font-medium text-white/70">Minutos de música</div>
						</div>
						<div class="rounded-2xl border border-white/10 bg-black/30 p-4">
							<div class="text-2xl font-extrabold text-white tabular-nums">
								{{ rewindData.unique_artists }}
							</div>
							<div class="mt-1 text-xs font-medium text-white/70">Artistas distintos</div>
						</div>
						<div class="rounded-2xl border border-white/10 bg-black/30 p-4">
							<div class="text-2xl font-extrabold text-white tabular-nums">
								{{ rewindData.unique_tracks }}
							</div>
							<div class="mt-1 text-xs font-medium text-white/70">Temas distintos</div>
						</div>
					</div>
				</div>

				<!-- Slide 1: Artista #1 -->
				<div v-else-if="activeSlide === 1 && rewindData" class="rewind-slide-enter space-y-5 text-center">
					<p class="text-xs font-bold tracking-widest text-[var(--accent-primary)] uppercase">
						El dueño de tu consola
					</p>
					<h1 id="rewind-title" class="text-2xl font-black text-white">
						Tu Artista #1 del {{ rewindData.year }}
					</h1>

					<template v-if="topArtistsList[0]">
						<div class="flex justify-center">
							<img
								v-if="topArtistHeroUrl"
								v-bind="{ 'data-testid': 'rewind-top-artist-img' }"
								:src="topArtistHeroUrl"
								:alt="topArtistsList[0].artist"
								referrerpolicy="no-referrer"
								decoding="async"
								class="h-40 w-40 rounded-3xl border border-white/20 object-cover shadow-2xl"
								@error="markArtistResultBroken(artistImagesMap[topArtistsList[0].artist])"
							/>
							<CoverImage
								v-else
								:path="topArtistsList[0].cover_path"
								size="h-40 w-40 shadow-2xl border border-white/20"
								rounded="rounded-3xl"
								:size-px="512"
							/>
						</div>
						<div class="space-y-1">
							<div class="text-2xl font-black text-white">{{ topArtistsList[0].artist }}</div>
							<p class="text-sm text-white/80 tabular-nums">
								{{ topArtistsList[0].play_count }}
								{{ topArtistsList[0].play_count === 1 ? 'escucha' : 'escuchas' }} •
								{{ topArtistsList[0].track_count }}
								{{ topArtistsList[0].track_count === 1 ? 'tema' : 'temas' }}
							</p>
							<p class="text-xs text-[var(--accent-primary)]">
								Insignia del año: {{ topArtistsList[0].top_track_title }}
							</p>
						</div>
					</template>
				</div>

				<!-- Slide 2: Top 5 Artistas -->
				<div v-else-if="activeSlide === 2 && rewindData" class="rewind-slide-enter space-y-4">
					<div>
						<p class="text-xs font-bold tracking-widest text-emerald-300 uppercase">
							Ranking {{ rewindData.year }}
						</p>
						<h1 id="rewind-title" class="text-2xl font-black text-white">Tus Top Artistas</h1>
					</div>

					<ol class="space-y-2.5">
						<li
							v-for="(artist, idx) in topArtistsList.slice(0, 5)"
							:key="artist.artist"
							class="rounded-2xl border border-white/10 bg-black/30 p-3"
						>
							<div class="flex items-center gap-3">
								<span class="w-5 text-sm font-black text-[var(--accent-primary)] tabular-nums">
									#{{ idx + 1 }}
								</span>
								<img
									v-if="getArtistPhotoUrl(artist.artist, 'medium')"
									v-bind="{ 'data-testid': 'rewind-artist-item-img' }"
									:src="getArtistPhotoUrl(artist.artist, 'medium')!"
									:alt="artist.artist"
									referrerpolicy="no-referrer"
									decoding="async"
									loading="lazy"
									class="h-10 w-10 shrink-0 rounded-lg object-cover"
									@error="markArtistResultBroken(artistImagesMap[artist.artist])"
								/>
								<CoverImage
									v-else
									:path="artist.cover_path"
									size="h-10 w-10 shrink-0"
									rounded="rounded-lg"
									:size-px="128"
								/>
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm font-bold text-white">{{ artist.artist }}</div>
									<div class="text-xs text-white/65 tabular-nums">
										{{ artist.play_count }} {{ artist.play_count === 1 ? 'vez' : 'veces' }} •
										{{ artist.track_count }} {{ artist.track_count === 1 ? 'tema' : 'temas' }}
									</div>
								</div>
							</div>
							<div class="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
								<div
									class="rewind-bar h-full origin-left rounded-full bg-[var(--accent-primary)]"
									:style="{ transform: `scaleX(${artist.play_count / maxArtistPlays})` }"
								/>
							</div>
						</li>
					</ol>
				</div>

				<!-- Slide 3: Temón #1 + Top 5 Temas -->
				<div v-else-if="activeSlide === 3 && rewindData" class="rewind-slide-enter space-y-4">
					<div>
						<p class="text-xs font-bold tracking-widest text-rose-300 uppercase">En loop todo el año</p>
						<h1 id="rewind-title" class="text-2xl font-black text-white">Tus Temazos Más Escuchados</h1>
						<p class="text-xs text-white/65">Tocá un tema para escucharlo en el popurrí</p>
					</div>

					<ol class="space-y-2">
						<li v-for="(track, idx) in topTracksList.slice(0, 5)" :key="track.path">
							<button
								type="button"
								class="flex w-full cursor-pointer items-center gap-3 rounded-2xl border border-white/10 bg-black/30 p-2.5 text-left transition-colors hover:bg-white/10"
								:class="{
									'border-[var(--accent-primary)]/60 bg-black/45': medleyTrack?.path === track.path,
								}"
								@click="track.available && jumpToTrack(track.path)"
							>
								<span class="w-5 text-sm font-black text-[var(--accent-primary)] tabular-nums">
									#{{ idx + 1 }}
								</span>
								<CoverImage
									:path="track.path"
									size="h-11 w-11 shrink-0"
									rounded="rounded-lg"
									:size-px="128"
								/>
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm font-bold text-white">{{ track.title }}</div>
									<div class="truncate text-xs text-white/70">
										{{ track.artist }} • {{ track.play_count }}
										{{ track.play_count === 1 ? 'vez' : 'veces' }}
									</div>
								</div>
								<i
									v-if="medleyTrack?.path === track.path"
									class="material-icons !text-lg text-[var(--accent-primary)]"
								>
									equalizer
								</i>
							</button>
						</li>
					</ol>
				</div>

				<!-- Slide 4: Resumen final -->
				<div v-else-if="activeSlide === 4 && rewindData" class="rewind-slide-enter space-y-5">
					<div class="space-y-1">
						<p class="text-xs font-bold tracking-widest text-amber-300 uppercase">Resumen de La Rockola</p>
						<h1 id="rewind-title" class="text-2xl font-black text-white">
							Tu Postal {{ rewindData.year }}
						</h1>
					</div>

					<div class="space-y-3 rounded-3xl border border-white/15 bg-black/35 p-5">
						<div class="flex items-center justify-between border-b border-white/10 pb-3">
							<span class="text-xs font-medium text-white/70">Mes más manija</span>
							<span class="text-base font-black text-[var(--accent-primary)]">
								{{ peakMonthName }}
								<template v-if="rewindData.peak_month">({{ rewindData.peak_month.plays }})</template>
							</span>
						</div>

						<div class="flex items-center justify-between border-b border-white/10 pb-3">
							<span class="text-xs font-medium text-white/70">Artista #1</span>
							<span class="truncate pl-4 text-sm font-bold text-white">
								{{ topArtistsList[0]?.artist || '—' }}
							</span>
						</div>

						<div class="flex items-center justify-between border-b border-white/10 pb-3">
							<span class="text-xs font-medium text-white/70">Temón #1</span>
							<span class="truncate pl-4 text-sm font-bold text-white">
								{{ topTracksList[0]?.title || '—' }}
							</span>
						</div>

						<div class="flex items-center justify-between">
							<span class="text-xs font-medium text-white/70">Favoritos en tu Top 10</span>
							<span class="text-sm font-bold text-white tabular-nums">
								{{ rewindData.favorites_in_top_count }}
							</span>
						</div>
					</div>

					<button
						type="button"
						class="w-full cursor-pointer rounded-2xl border border-white/15 bg-white/10 py-3 text-sm font-bold text-white transition-colors hover:bg-white/20"
						@click="goToSlide(0)"
					>
						Volver a ver el Rewind
					</button>
				</div>
			</main>

			<!-- Controles inferiores de navegación -->
			<footer v-if="hasContent" class="relative z-10 flex items-center justify-between gap-3">
				<button
					type="button"
					v-bind="{ 'data-testid': 'rewind-prev-btn' }"
					:disabled="activeSlide === 0"
					class="inline-flex cursor-pointer items-center gap-1 rounded-full border border-white/15 bg-black/30 px-4 py-2 text-xs font-bold text-white transition-opacity disabled:cursor-not-allowed disabled:opacity-35"
					@click="prevSlide"
				>
					<i class="material-icons !text-base">chevron_left</i>
					<span>Anterior</span>
				</button>

				<span class="text-xs font-semibold text-white/60 tabular-nums">
					{{ activeSlide + 1 }} / {{ TOTAL_SLIDES }}
				</span>

				<button
					v-if="activeSlide < TOTAL_SLIDES - 1"
					type="button"
					v-bind="{ 'data-testid': 'rewind-next-btn' }"
					class="inline-flex cursor-pointer items-center gap-1 rounded-full bg-[var(--accent-primary)] px-4 py-2 text-xs font-bold text-[#120e0b] shadow-md transition-transform active:scale-95"
					@click="nextSlide"
				>
					<span>Siguiente</span>
					<i class="material-icons !text-base">chevron_right</i>
				</button>
				<button
					v-else
					type="button"
					class="inline-flex cursor-pointer items-center gap-1 rounded-full bg-white px-4 py-2 text-xs font-bold text-[#120e0b] shadow-md"
					@click="handleClose"
				>
					<span>Listo</span>
				</button>
			</footer>
		</div>
	</dialog>
</template>

<style scoped>
	/* Contención de scroll obligatoria para diálogo modal sin alterar overflow del root */
	.rewind-dialog:modal {
		overscroll-behavior: contain;
	}
	.rewind-dialog::backdrop {
		overflow: hidden;
		overscroll-behavior: contain;
		background: rgba(10, 8, 6, 0.86);
	}

	@media (prefers-reduced-motion: no-preference) {
		.rewind-dialog[open] {
			animation: rewind-modal-in 200ms ease-out;
		}
		.rewind-slide-enter {
			animation: rewind-slide-in 220ms ease-out;
		}
		.rewind-bar {
			transition: transform 350ms cubic-bezier(0.22, 1, 0.36, 1);
		}
	}

	@keyframes rewind-modal-in {
		from {
			opacity: 0;
			transform: scale(0.96) translateY(8px);
		}
		to {
			opacity: 1;
			transform: scale(1) translateY(0);
		}
	}

	@keyframes rewind-slide-in {
		from {
			opacity: 0;
			transform: translateY(6px);
		}
		to {
			opacity: 1;
			transform: translateY(0);
		}
	}
</style>
