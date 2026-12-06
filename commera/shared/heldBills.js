import { computed, ref } from 'vue'
import { __, useMethodAction, useMethodRead, usePlugin } from '@commera/admin'
import { BILL_API } from './api'
import { leaveLayers } from './backHistory'
import { useBill } from './bill'

export function useHeldBills() {
	const { navigate, toast } = usePlugin()
	const { bill, save } = useBill()
	const heldRequest = useMethodRead(`${BILL_API}get_held_bills`, { quiet: true })
	const discardRequest = useMethodAction(`${BILL_API}discard_bill`)
	const discardAllRequest = useMethodAction(`${BILL_API}discard_held_bills`)
	const heldOpen = ref(false)
	const discardingName = ref(null)
	const estimateName = ref(null)
	const heldBills = computed(() => (heldRequest.data ?? []).filter((heldBill) => heldBill.name !== bill.name))

	async function showHeldBills() {
		heldOpen.value = true
		await heldRequest.reload()
	}

	async function resumeBill(name) {
		if (!(await save())) return
		heldOpen.value = false
		leaveLayers()
		navigate(`pos/${name}`)
	}

	async function discardBill(name) {
		discardingName.value = name
		try {
			await discardRequest.submit({ name })
			toast.success(__('Bill {0} discarded', [name]))
		} catch {
			// The request already toasts the server's message.
		}
		discardingName.value = null
		await heldRequest.reload()
	}

	async function discardAllBills() {
		const names = heldBills.value.map((heldBill) => heldBill.name)
		if (!names.length) return
		try {
			await discardAllRequest.submit({ names })
			toast.success(__('{0} held bills discarded', [names.length]))
		} catch {
			// The request already toasts the server's message.
		}
		await heldRequest.reload()
	}

	// The open bill is not in the held list, so the cart clears it through the same discard.
	async function discardOpenBill() {
		if (!bill.name) return true
		try {
			await discardRequest.submit({ name: bill.name })
			return true
		} catch {
			return false
		}
	}

	return {
		heldRequest,
		heldBills,
		heldOpen,
		discardingName,
		discardingAll: computed(() => discardAllRequest.loading),
		estimateName,
		showHeldBills,
		resumeBill,
		discardBill,
		discardAllBills,
		discardOpenBill,
	}
}
