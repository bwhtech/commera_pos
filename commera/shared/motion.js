function prefersReducedMotion() {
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
