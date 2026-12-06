<script>
export const plugin = { label: 'Spoken names', requires: 'Item' }
</script>

<script setup>
import { computed, ref, watch } from 'vue'
import { FormControl, Skeleton } from 'frappe-ui'
import { __, useCard, useMethodRead, usePlugin } from '@commera/admin'
import SpokenNames from '../../../components/SpokenNames.vue'

const { record } = usePlugin()
const card = useCard()
const chosenItem = ref('')

const itemsRequest = useMethodRead('frappe.client.get_list', {
	params: () => ({
		doctype: 'Item',
		fields: JSON.stringify(['name', 'item_name']),
		filters: JSON.stringify({ has_variants: 0, disabled: 0 }),
		or_filters: JSON.stringify({ name: record.value.name, variant_of: record.value.name }),
		order_by: 'name asc',
		limit_page_length: 200,
	}),
	refetch: true,
	quiet: true,
})

const items = computed(() => itemsRequest.data ?? [])
const itemOptions = computed(() => {
	const names = items.value.map((item) => item.item_name || item.name)
	const shared = names.length > 1 ? sharedPrefix(names) : ''
	return items.value.map((item, index) => ({ label: names[index].slice(shared.length) || item.name, value: item.name }))
})

function sharedPrefix(names) {
	let prefix = names[0]
	for (const name of names) while (!name.startsWith(prefix)) prefix = prefix.slice(0, -1)
	const boundary = prefix.lastIndexOf(' - ')
	return boundary >= 0 ? prefix.slice(0, boundary + 3) : ''
}

watch(
	items,
	(list) => {
		if (!list.some((item) => item.name === chosenItem.value)) chosenItem.value = list[0]?.name ?? ''
	},
	{ immediate: true }
)
watch(
	() => Boolean(itemsRequest.error) || Boolean(itemsRequest.data && !items.value.length),
	(hidden) => card.setHidden(hidden),
	{ immediate: true }
)
</script>

<template>
	<Skeleton v-if="itemsRequest.loading && !itemsRequest.data" class="h-16 w-full rounded-4" />
	<div v-else-if="chosenItem" class="flex flex-col gap-3">
		<FormControl
			v-if="itemOptions.length > 1"
			v-model="chosenItem"
			type="select"
			:label="__('Sold as')"
			:options="itemOptions"
		/>
		<SpokenNames :key="chosenItem" :item-code="chosenItem" @denied="card.hide()" />
	</div>
</template>
