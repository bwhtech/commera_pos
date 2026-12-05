import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'

export const KEYPAD_KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', 'backspace']

export function pressKey(current, key, { allowDecimals = true, maxDecimals = 2 } = {}) {
	if (key === 'backspace') return current.slice(0, -1)
	if (key === '.' && (!allowDecimals || current.includes('.'))) return current
	const decimals = current.split('.')[1]
	if (decimals && decimals.length >= maxDecimals) return current
	return current === '0' && key !== '.' ? key : current + key
}

export function roundMoney(amount) {
	return Math.round((Number(amount) || 0) * 100) / 100
}

export function useKeypadKeys(isActive, { press, enter }) {
	function readKey(event) {
		if (!isActive() || event.metaKey || event.ctrlKey || event.altKey) return
		if (/^[0-9.]$/.test(event.key)) press(event.key)
		else if (event.key === 'Backspace') press('backspace')
		else if (event.key === 'Enter' && enter) enter()
		else return
		event.preventDefault()
	}

	onMounted(() => window.addEventListener('keydown', readKey))
	onBeforeUnmount(() => window.removeEventListener('keydown', readKey))
}

export function useAmountEntry() {
	const entries = reactive({})
	const selected = ref(null)
	let fresh = true

	function select(key, initial) {
		selected.value = key
		if (initial !== undefined) entries[key] = initial ? String(roundMoney(initial)) : ''
		fresh = true
	}

	function press(key) {
		if (!selected.value) return
		const current = fresh ? '' : (entries[selected.value] ?? '')
		fresh = false
		entries[selected.value] = pressKey(current, key)
	}

	function amountOf(key) {
		return roundMoney(entries[key])
	}

	function clear() {
		for (const key of Object.keys(entries)) delete entries[key]
		selected.value = null
		fresh = true
	}

	return { entries, selected, select, press, amountOf, clear }
}
