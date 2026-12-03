import { describe, it, expect, vi } from 'vitest';
import { mount } from '@vue/test-utils';
import CoverImage from '@/components/ui/CoverImage.vue';

describe('CoverImage.vue', () => {
	it('renders <img> with coverUrl when a valid local path is passed', () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: '/music/album.flac',
				size: 'h-12 w-12',
			},
		});

		const img = wrapper.find('img');
		expect(img.exists()).toBe(true);
		expect(img.attributes('src')).toContain('/cover?path=');
		expect(img.classes()).toContain('h-12');
		expect(img.classes()).toContain('w-12');
	});

	it('renders fallback icon placeholder when path is null', () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: null,
			},
		});

		expect(wrapper.find('img').exists()).toBe(false);
		expect(wrapper.find('.material-icons').text()).toBe('album');
	});

	it('switches to fallback when image load fails', async () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: '/music/corrupted_cover.mp3',
			},
		});

		const img = wrapper.find('img');
		expect(img.exists()).toBe(true);
		await img.trigger('error');

		expect(wrapper.find('img').exists()).toBe(false);
		expect(wrapper.find('.material-icons').exists()).toBe(true);
	});

	it('uses 512px size by default and allows custom sizePx or null', () => {
		const wrapperDefault = mount(CoverImage, {
			props: { path: '/music/song.mp3' },
		});
		expect(wrapperDefault.find('img').attributes('src')).toContain('&size=512');

		const wrapper512 = mount(CoverImage, {
			props: { path: '/music/song.mp3', sizePx: 512 },
		});
		expect(wrapper512.find('img').attributes('src')).toContain('&size=512');

		const wrapperOrig = mount(CoverImage, {
			props: { path: '/music/song.mp3', sizePx: null },
		});
		expect(wrapperOrig.find('img').attributes('src')).not.toContain('&size=');
	});

	it('renders loading skeleton until image finishes loading and resets when path changes', async () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: '/music/first.flac',
				sizePx: 128,
			},
		});

		expect(wrapper.find('.cover-skeleton').exists()).toBe(true);
		const img = wrapper.find('img.cover-main-img');
		expect(img.exists()).toBe(true);
		expect(img.classes()).toContain('opacity-0');

		await img.trigger('load');
		expect(wrapper.find('.cover-skeleton').exists()).toBe(false);
		expect(wrapper.find('img.cover-main-img').classes()).toContain('opacity-100');

		await wrapper.setProps({ path: '/music/second.flac' });
		expect(wrapper.find('.cover-skeleton').exists()).toBe(true);
		expect(wrapper.find('img.cover-main-img').classes()).toContain('opacity-0');
	});

	it('renders progressive 128px thumbnail layer when sizePx > 128', async () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: '/music/big.flac',
				sizePx: 512,
			},
		});

		const thumb = wrapper.find('img.cover-thumb-img');
		const main = wrapper.find('img.cover-main-img');
		expect(thumb.exists()).toBe(true);
		expect(thumb.attributes('src')).toContain('&size=128');
		expect(main.exists()).toBe(true);
		expect(main.attributes('src')).toContain('&size=512');

		// Al cargar la miniatura 128px desaparece el skeleton inmediatamente
		await thumb.trigger('load');
		expect(wrapper.find('.cover-skeleton').exists()).toBe(false);
	});

	it('does not defer loading with loading=lazy and marks cached complete images loaded after mount', async () => {
		const wrapper = mount(CoverImage, {
			props: {
				path: '/music/cached.flac',
				sizePx: 128,
			},
		});

		const imgEl = wrapper.find('img.cover-main-img');
		expect(imgEl.exists()).toBe(true);
		expect(imgEl.attributes('loading')).toBeUndefined();

		Object.defineProperty(imgEl.element, 'complete', { value: true, configurable: true });
		Object.defineProperty(imgEl.element, 'naturalWidth', { value: 128, configurable: true });

		// Al re-evaluar tras cambiar path con imagen ya completa en caché, debe mostrarse
		await wrapper.setProps({ path: '/music/cached-2.flac' });
		await wrapper.vm.$nextTick();
		expect(wrapper.find('img.cover-main-img').classes()).toContain('opacity-100');
	});

	it('virtualizes <img> rendering when lazy=true using IntersectionObserver', async () => {
		vi.useFakeTimers();
		let observerCb: ((entries: Array<{ target: Element; isIntersecting: boolean }>) => void) | null = null;
		const unobserveMock = vi.fn();
		const observeMock = vi.fn();

		class MockIntersectionObserver {
			constructor(cb: (entries: Array<{ target: Element; isIntersecting: boolean }>) => void) {
				observerCb = cb;
			}
			observe = observeMock;
			disconnect = vi.fn();
			unobserve = unobserveMock;
		}

		const origIO = globalThis.IntersectionObserver;
		(globalThis as any).IntersectionObserver = MockIntersectionObserver;

		try {
			const wrapper = mount(CoverImage, {
				props: {
					path: '/music/lazy.flac',
					sizePx: 128,
					lazy: true,
				},
			});

			expect(observeMock).toHaveBeenCalled();
			expect(wrapper.find('img').exists()).toBe(false);

			observerCb?.([{ target: wrapper.element, isIntersecting: true }]);
			vi.advanceTimersByTime(60);
			await wrapper.vm.$nextTick();
			expect(wrapper.find('img.cover-main-img').exists()).toBe(true);

			observerCb?.([{ target: wrapper.element, isIntersecting: false }]);
			await wrapper.vm.$nextTick();
			expect(wrapper.find('img').exists()).toBe(false);

			// Al volver a entrar en viewport con la imagen ya cacheada (complete + naturalWidth > 0), debe quedar visible
			observerCb?.([{ target: wrapper.element, isIntersecting: true }]);
			vi.advanceTimersByTime(60);
			await wrapper.vm.$nextTick();
			const reenteredImg = wrapper.find('img.cover-main-img');
			expect(reenteredImg.exists()).toBe(true);
			Object.defineProperty(reenteredImg.element, 'complete', { value: true, configurable: true });
			Object.defineProperty(reenteredImg.element, 'naturalWidth', { value: 128, configurable: true });
			// Simulamos re-evaluación post-mount cuando complete ya era true al re-entrar
			observerCb?.([{ target: wrapper.element, isIntersecting: false }]);
			await wrapper.vm.$nextTick();
			observerCb?.([{ target: wrapper.element, isIntersecting: true }]);
			vi.advanceTimersByTime(60);
			await wrapper.vm.$nextTick();
			// Si el DOM ya tiene complete/naturalWidth antes de flush post, syncLoadedFromDom lo marca loaded
			const img2 = wrapper.find('img.cover-main-img');
			Object.defineProperty(img2.element, 'complete', { value: true, configurable: true });
			Object.defineProperty(img2.element, 'naturalWidth', { value: 128, configurable: true });
			await img2.trigger('load');
			expect(img2.classes()).toContain('opacity-100');

			wrapper.unmount();
			expect(unobserveMock).toHaveBeenCalled();
		} finally {
			vi.useRealTimers();
			(globalThis as any).IntersectionObserver = origIO;
		}
	});
});
