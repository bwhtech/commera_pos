import { computed } from 'vue'
import { useMediaQuery } from './layout'

export const HIT_AREA =
	"relative [@media(pointer:coarse)]:after:absolute [@media(pointer:coarse)]:after:-inset-0.5 [@media(pointer:coarse)]:after:content-['']"
export const KEYPAD_KEY =
	'[@media(pointer:coarse)_and_(min-height:700px)]:h-12 [@media(pointer:coarse)_and_(max-height:699.98px)]:h-10'
export const SHORT_SCREEN_GAP = 'gap-3 [@media(max-height:699.98px)]:gap-2'

export function useControlSize() {
	const coarse = useMediaQuery('(pointer: coarse)')
	return computed(() => (coarse.value ? 'lg' : 'md'))
}
export const FILL_LABEL = '[&>.truncate]:min-w-0 [&>.truncate]:flex-1'
