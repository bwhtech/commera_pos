export function createMoneyFormatter(currency) {
	const formatter = new Intl.NumberFormat(undefined, {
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
