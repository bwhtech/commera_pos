import { computed, ref } from 'vue'

export function useViewStack(root = { name: 'cart' }) {
	const stack = ref([root])
	const direction = ref('forward')
	const current = computed(() => stack.value[stack.value.length - 1])
	const canGoBack = computed(() => stack.value.length > 1)

	function push(view) {
		direction.value = 'forward'
		stack.value = [...stack.value, view]
	}

	function back() {
		if (!canGoBack.value) return
		direction.value = 'back'
		stack.value = stack.value.slice(0, -1)
	}

	function reset(...views) {
		direction.value = 'forward'
		stack.value = [root, ...views]
	}

	function replace(view) {
		direction.value = 'forward'
		stack.value = [...stack.value.slice(0, -1), view]
	}

	return { stack, direction, current, canGoBack, push, back, reset, replace }
}
