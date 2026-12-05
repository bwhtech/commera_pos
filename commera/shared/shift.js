import { computed, ref } from 'vue'
import { __, useMethodRead, usePage, usePlugin } from '@commera/admin'
import { SHIFT_API } from './api'

export function useShift(phone) {
	const { toast } = usePlugin()
	const shiftRequest = useMethodRead(`${SHIFT_API}get_shift`, { quiet: true })
	const openShiftOpen = ref(false)
	const closeShiftOpen = ref(false)
	const shiftMissing = computed(() => shiftRequest.data === null && !shiftRequest.loading && !shiftRequest.error)
	const shiftOutdated = computed(() => Boolean(shiftRequest.data?.is_outdated))

	usePage().setActions(() =>
		shiftRequest.data && !phone.value
			? [{ label: __('Close shift'), icon: 'clock', onClick: () => (closeShiftOpen.value = true) }]
			: []
	)

	async function shiftClosed() {
		toast.success(__('Shift closed'))
		await shiftRequest.reload()
	}

	async function shiftOpened(shift) {
		toast.success(__('Shift {0} opened', [shift.name]))
		await shiftRequest.reload()
	}

	return { shiftRequest, openShiftOpen, closeShiftOpen, shiftMissing, shiftOutdated, shiftClosed, shiftOpened }
}
