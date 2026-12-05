import { onBeforeUnmount, ref } from 'vue'
import { animate } from './motion'

const SLOP = 8
const COMMIT_RATIO = 0.6

export function useSwipeReveal(target, { actionWidth = 88, onCommit }) {
	const isOpen = ref(false)
	const isDragging = ref(false)
	let gesture = null
	let offset = 0

	function place(value, duration = 0) {
		offset = value
		const element = target.value
		if (!element) return Promise.resolve()
		const transform = `translateX(${value}px)`
		if (!duration) {
			element.style.transform = transform
			return Promise.resolve()
		}
		return animate(element, [{ transform: element.style.transform || 'translateX(0)' }, { transform }], {
			duration,
			easing: 'cubic-bezier(0.32, 0.72, 0, 1)',
		}).then(() => (element.style.transform = transform))
	}

	function close() {
		isOpen.value = false
		return place(0, 220)
	}

	function onPointerDown(event) {
		if (event.pointerType === 'mouse' || !event.isPrimary) return
		gesture = { x: event.clientX, y: event.clientY, start: offset, state: 'pending', id: event.pointerId }
	}

	function onPointerMove(event) {
		if (!gesture || event.pointerId !== gesture.id) return
		const deltaX = event.clientX - gesture.x
		const deltaY = event.clientY - gesture.y
		if (gesture.state === 'pending') {
			if (Math.abs(deltaY) > SLOP && Math.abs(deltaY) > Math.abs(deltaX)) {
				gesture = null
				return
			}
			if (Math.abs(deltaX) <= SLOP) return
			gesture.state = 'dragging'
			isDragging.value = true
			event.currentTarget.setPointerCapture?.(event.pointerId)
		}
		const width = target.value?.offsetWidth ?? 0
		place(Math.min(0, Math.max(-width, gesture.start + deltaX)))
	}

	async function onPointerUp(event) {
		if (!gesture || event.pointerId !== gesture.id) return
		const wasDragging = gesture.state === 'dragging'
		gesture = null
		if (!wasDragging) return
		requestAnimationFrame(() => (isDragging.value = false))
		const width = target.value?.offsetWidth ?? 0
		if (-offset > width * COMMIT_RATIO) {
			await place(-width, 180)
			onCommit()
			return
		}
		isOpen.value = -offset > actionWidth / 2
		place(isOpen.value ? -actionWidth : 0, 220)
	}

	function onPointerCancel() {
		if (gesture?.state === 'dragging') close()
		gesture = null
		isDragging.value = false
	}

	function onClickCapture(event) {
		if (isDragging.value) {
			event.preventDefault()
			event.stopPropagation()
		} else if (isOpen.value) {
			event.preventDefault()
			event.stopPropagation()
			close()
		}
	}

	return {
		isOpen,
		close,
		handlers: {
			onPointerdown: onPointerDown,
			onPointermove: onPointerMove,
			onPointerup: onPointerUp,
			onPointercancel: onPointerCancel,
			onClickCapture,
		},
	}
}

export function useLongPress(onLongPress, { delay = 450 } = {}) {
	const pressing = ref(false)
	let timer = null
	let start = null

	function cancel() {
		clearTimeout(timer)
		timer = null
		pressing.value = false
	}

	function onPointerDown(event) {
		if (!event.isPrimary || event.button > 0) return
		start = { x: event.clientX, y: event.clientY }
		pressing.value = true
		timer = setTimeout(() => {
			cancel()
			swallowNextClick()
			navigator.vibrate?.(10)
			onLongPress()
		}, delay)
	}

	function onPointerMove(event) {
		if (!timer) return
		if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > SLOP) cancel()
	}

	onBeforeUnmount(cancel)

	return {
		pressing,
		handlers: {
			onPointerdown: onPointerDown,
			onPointermove: onPointerMove,
			onPointerup: cancel,
			onPointercancel: cancel,
			onPointerleave: cancel,
			onContextmenu: (event) => pressing.value && event.preventDefault(),
		},
	}
}

function swallowNextClick() {
	const swallow = (event) => {
		event.preventDefault()
		event.stopPropagation()
	}
	window.addEventListener('click', swallow, { capture: true, once: true })
	window.addEventListener('pointerup', () => setTimeout(() => window.removeEventListener('click', swallow, true), 400), {
		once: true,
	})
}
