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

	return { heldRequest, heldBills, heldOpen, discardingName, estimateName, showHeldBills, resumeBill, discardBill }
}
