import { reactive, ref } from 'vue'
import { useKeyReader } from './keys'

export const KEYPAD_KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', 'backspace']
const KEYPAD_CHARACTERS = /^[0-9.]$/

export function pressKey(current, key, { allowDecimals = true, maxDecimals = 2, maxIntegerDigits = 7 } = {}) {
	if (key === 'backspace') return current.slice(0, -1)
	if (key === '.') return !allowDecimals || current.includes('.') ? current : current + key
	const [integer, decimals] = current.split('.')
	if (decimals !== undefined) return decimals.length >= maxDecimals ? current : current + key
	if (current === '0') return key
	return integer.length >= maxIntegerDigits ? current : current + key
}

export function roundMoney(amount) {
	return Math.round((Number(amount) || 0) * 100) / 100
}

export function useKeypadKeys(isActive, { press, enter }) {
	useKeyReader({
		isActive,
		keys: KEYPAD_CHARACTERS,
		onKey(key) {
			if (KEYPAD_CHARACTERS.test(key)) press(key)
			else if (key === 'Backspace') press('backspace')
			else if (key === 'Enter' && enter) enter()
			else return false
			return true
		},
	})
}

export function useNumberEntry(options = () => ({})) {
	const value = ref('')
	let fresh = true

	function set(text) {
		value.value = text
		fresh = true
	}

	function press(key) {
		const current = fresh ? '' : value.value
		fresh = false
		value.value = pressKey(current, key, options())
	}

	return { value, set, press }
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
