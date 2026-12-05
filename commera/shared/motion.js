import { onBeforeUnmount, ref } from 'vue'

export const PHONE_QUERY = '(max-width: 639.98px)'

export function prefersReducedMotion() {
	return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

export function animate(element, keyframes, options) {
	if (!element?.animate || prefersReducedMotion()) return Promise.resolve()
	return element.animate(keyframes, options).finished.catch(() => {})
}

export function bump(element) {
	return animate(element, [{ transform: 'scale(1)' }, { transform: 'scale(1.18)' }, { transform: 'scale(1)' }], {
		duration: 260,
		easing: 'cubic-bezier(0.23, 1, 0.32, 1)',
	})
}

export function useMediaQuery(query) {
	const list = window.matchMedia(query)
	const matches = ref(list.matches)
	const update = (event) => (matches.value = event.matches)
	list.addEventListener('change', update)
	onBeforeUnmount(() => list.removeEventListener('change', update))
	return matches
}

export function usePhone() {
	return useMediaQuery(PHONE_QUERY)
}
