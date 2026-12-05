import { __ } from '@commera/admin'

const NUMBER_FORMAT_LOCALES = {
	'#,##,###.##': 'en-IN',
	'#.###,##': 'de-DE',
	'#.###': 'de-DE',
	'# ###,##': 'fr-FR',
	"#'###.##": 'de-CH',
}

export function createMoneyFormatter(currency, numberFormat) {
	const formatter = new Intl.NumberFormat(NUMBER_FORMAT_LOCALES[numberFormat] ?? 'en-US', {
		style: 'currency',
		currency: currency || 'INR',
		minimumFractionDigits: 2,
		maximumFractionDigits: 2,
	})
	return (amount) => formatter.format(Number(amount) || 0)
}

export function formatQty(qty) {
	return Number(qty || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
}

export function roundQty(qty, mustBeWholeNumber) {
	return mustBeWholeNumber ? Math.round(qty) : Math.round(qty * 1000) / 1000
}

export function errorText(error) {
	const message = error?.messages?.[0] || error?.message || ''
	const text = new DOMParser().parseFromString(message, 'text/html').body.textContent || ''
	return text.replace(/^\w+Error: /, '').trim()
}

export function itemCount(count) {
	return count === 1 ? __('1 item') : __('{0} items', [count])
}

export function saveProblemText(saveState, online) {
	if (saveState === 'conflict') return __('Changed on another screen')
	if (saveState !== 'error') return ''
	return online ? __('Not saved, will retry') : __('Offline, will retry')
}
