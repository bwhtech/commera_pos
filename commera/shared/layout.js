import { onBeforeUnmount, ref } from 'vue'

const PHONE_QUERY = '(max-width: 639.98px)'
const COMPACT_QUERY = '(max-width: 1023.98px)'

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

export function useCompact() {
	return useMediaQuery(COMPACT_QUERY)
}
