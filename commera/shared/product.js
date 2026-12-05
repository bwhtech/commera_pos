import { __ } from '@commera/admin'
import { getRememberedUnit } from './feedback'

const INITIALS_TONES = [
	'bg-surface-blue-3 text-ink-blue-7',
	'bg-surface-green-3 text-ink-green-7',
	'bg-surface-amber-3 text-ink-amber-7',
	'bg-surface-violet-3 text-ink-violet-7',
	'bg-surface-pink-3 text-ink-pink-7',
	'bg-surface-cyan-3 text-ink-cyan-7',
]
const LOW_STOCK = 5
const LATIN = /\p{Script=Latin}/u
const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' })

function firstGraphemes(word, count) {
	return Array.from(graphemes.segment(word), (part) => part.segment)
		.slice(0, count)
		.join('')
}

export function productInitials(name) {
	const words = name.split(/\s+/).filter((word) => /^\p{L}/u.test(word))
	if (!words.length) return firstGraphemes(name.trim(), 1)
	if (words.length === 1) return firstGraphemes(words[0], 2).toUpperCase()
	const first = firstGraphemes(words[0], 1)
	const last = firstGraphemes(words[words.length - 1], 1)
	if (LATIN.test(first) !== LATIN.test(last)) return first.toUpperCase()
	return (first + last).toUpperCase()
}

export function initialsTone(name) {
	let hash = 0
	for (const character of name) {
		hash = (character.charCodeAt(0) + ((hash << 5) - hash)) | 0
	}
	return INITIALS_TONES[Math.abs(hash) % INITIALS_TONES.length]
}

export function isLowStock(stockQty) {
	return stockQty <= LOW_STOCK
}

export function categoryOptions(itemGroups, hasFavorites) {
	return [
		...(hasFavorites ? [{ label: __('Favorites'), value: 'favorites', iconLeft: 'lucide-star' }] : []),
		{ label: __('All'), value: 'all' },
		...itemGroups.map((group) => ({ label: group.label, value: group.name })),
	]
}

export function rememberedUnitOf(product) {
	const remembered = getRememberedUnit(product.item_code)
	return product.uoms.find((unit) => unit.uom === remembered) ?? null
}

export function displayUnitOf(product) {
	return (
		rememberedUnitOf(product) ??
		product.uoms.find((unit) => unit.uom === product.default_uom) ??
		product.uoms[0]
	)
}
