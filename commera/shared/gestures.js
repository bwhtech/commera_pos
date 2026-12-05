import { onBeforeUnmount, ref } from 'vue'
import { animate } from './motion'

const SLOP = 8
const COMMIT_RATIO = 0.6
const CLICK_SWALLOW_WINDOW = 400
let openSwipeClose = null

export function useSwipeReveal(target, { actionWidth = 88, onCommit }) {
	const isOpen = ref(false)
	const isDragging = ref(false)
	let gesture = null
	let offset = 0
	let placement = 0

	function place(value, duration = 0) {
		offset = value
		placement += 1
		const element = target.value
		if (!element) return Promise.resolve()
		const transform = `translateX(${value}px)`
		const startTransform = getComputedStyle(element).transform
		for (const running of element.getAnimations()) running.cancel()
		if (!duration) {
			element.style.transform = transform
			return Promise.resolve()
		}
		const thisPlacement = placement
		return animate(element, [{ transform: startTransform === 'none' ? 'translateX(0)' : startTransform }, { transform }], {
			duration,
			easing: 'cubic-bezier(0.32, 0.72, 0, 1)',
		}).then(() => {
			if (thisPlacement === placement) element.style.transform = transform
		})
	}

	function setOpen(value) {
		isOpen.value = value
		if (value) {
			if (openSwipeClose && openSwipeClose !== close) openSwipeClose()
			openSwipeClose = close
		} else if (openSwipeClose === close) {
			openSwipeClose = null
		}
	}

	function close() {
		setOpen(false)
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
			if (openSwipeClose && openSwipeClose !== close) openSwipeClose()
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
		setOpen(-offset > actionWidth / 2)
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

	onBeforeUnmount(() => {
		if (openSwipeClose === close) openSwipeClose = null
	})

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
	let pointerType = null

	function cancel() {
		clearTimeout(timer)
		timer = null
		pressing.value = false
	}

	function onPointerDown(event) {
		pointerType = event.pointerType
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
			onContextmenu: (event) => {
				if (pressing.value || pointerType === 'touch') event.preventDefault()
			},
		},
	}
}

function swallowNextClick() {
	const swallow = (event) => {
		event.preventDefault()
		event.stopPropagation()
		stop()
	}
	const release = () => setTimeout(stop, CLICK_SWALLOW_WINDOW)
	function stop() {
		window.removeEventListener('click', swallow, true)
		window.removeEventListener('pointerup', release, true)
		window.removeEventListener('pointercancel', release, true)
	}
	window.addEventListener('click', swallow, true)
	window.addEventListener('pointerup', release, { capture: true, once: true })
	window.addEventListener('pointercancel', release, { capture: true, once: true })
}
