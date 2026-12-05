import { onBeforeUnmount, onMounted } from 'vue'

const OFFSET_PROPERTY = '--commera-pos-toast-bottom'
const TOASTER_CLASSES = [
	'![--offset-bottom:var(--commera-pos-toast-bottom,24px)]',
	'![--mobile-offset-bottom:var(--commera-pos-toast-bottom,16px)]',
	'[&_[data-close-button]]:relative',
	'[&_[data-close-button]]:after:absolute',
	'[&_[data-close-button]]:after:-inset-3',
	"[&_[data-close-button]]:after:content-['']",
]
const GAP = 8

// Commera draws the toaster at the bottom of the screen, over the Pay bar and sheet footers; lift it above them.
export function useToastPlacement() {
	let toasters = []
	let observer = null

	function place() {
		const viewportHeight = window.innerHeight
		const tops = [...document.querySelectorAll('[data-toast-above]')]
			.map((element) => element.getBoundingClientRect())
			.filter((rect) => rect.height && rect.bottom > viewportHeight * 0.6)
			.map((rect) => rect.top)
		for (const toaster of toasters) {
			if (tops.length) toaster.style.setProperty(OFFSET_PROPERTY, `${viewportHeight - Math.min(...tops) + GAP}px`)
			else toaster.style.removeProperty(OFFSET_PROPERTY)
		}
	}

	onMounted(() => {
		toasters = [...document.querySelectorAll('[data-sonner-toaster]')]
		observer = new MutationObserver(place)
		for (const toaster of toasters) {
			toaster.classList.add(...TOASTER_CLASSES)
			observer.observe(toaster, { childList: true })
		}
	})
	onBeforeUnmount(() => {
		observer?.disconnect()
		for (const toaster of toasters) {
			toaster.classList.remove(...TOASTER_CLASSES)
			toaster.style.removeProperty(OFFSET_PROPERTY)
		}
	})
}
