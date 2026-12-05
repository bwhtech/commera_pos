import { onBeforeUnmount, onMounted, watch } from 'vue'

const LAYER_KEY = 'commeraPosLayer'
let leaving = false

export function leaveLayers() {
	leaving = true
}

function levelOf(state) {
	return Number(state?.[LAYER_KEY]) || 0
}

// Each open sheet or view gets a same-URL history entry, so the phone's Back closes it instead of leaving the bill.
export function useBackHistory({ depth, closeTop }) {
	let historyDepth = 0
	let expectingPop = false

	function sync() {
		if (leaving || expectingPop) return
		const target = depth()
		if (target > historyDepth) {
			for (let level = historyDepth + 1; level <= target; level++) {
				history.pushState({ ...history.state, [LAYER_KEY]: level }, '')
			}
			historyDepth = target
		} else if (target < historyDepth) {
			expectingPop = true
			history.go(target - historyDepth)
		}
	}

	function readPop(event) {
		historyDepth = levelOf(event.state)
		if (expectingPop) {
			expectingPop = false
			return sync()
		}
		for (let attempts = 0; depth() > historyDepth && attempts < 10; attempts++) {
			if (closeTop() === false) break
		}
		sync()
	}

	watch(depth, sync)
	onMounted(() => {
		leaving = false
		historyDepth = levelOf(history.state)
		window.addEventListener('popstate', readPop)
		sync()
	})
	onBeforeUnmount(() => window.removeEventListener('popstate', readPop))
}
