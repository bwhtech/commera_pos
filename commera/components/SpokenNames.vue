<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, Button, ErrorMessage, Skeleton, TextInput } from 'frappe-ui'
import { __, EmptyState, useMethodAction, useMethodRead } from '@commera/admin'
import { VOICE_API } from '../shared/api'
import { errorText } from '../shared/format'
import { HIT_AREA, useControlSize } from '../shared/sizes'

const props = defineProps({
	itemCode: { type: String, required: true },
})
const emit = defineEmits(['denied'])

const controlSize = useControlSize()
const newAlias = ref('')
const busyName = ref('')

const aliasesRequest = useMethodRead(`${VOICE_API}get_item_aliases`, {
	params: () => ({ item_code: props.itemCode }),
	refetch: true,
	quiet: true,
})
const addRequest = useMethodAction(`${VOICE_API}add_item_alias`)
const updateRequest = useMethodAction(`${VOICE_API}update_item_alias`)
const removeRequest = useMethodAction(`${VOICE_API}remove_item_alias`)

const aliases = computed(() => aliasesRequest.data ?? [])
const loadProblem = computed(() => (aliasesRequest.error ? errorText(aliasesRequest.error) : ''))

watch(
	() => aliasesRequest.error,
	(error) => {
		if (error?.type === 'PermissionError' || /PermissionError/.test(error?.message ?? '')) emit('denied')
	}
)

async function addAlias() {
	const alias = newAlias.value.trim()
	if (!alias) return
	try {
		await addRequest.submit({ item_code: props.itemCode, alias })
		newAlias.value = ''
		aliasesRequest.reload()
	} catch {
		return
	}
}

async function runRowAction(row, action) {
	busyName.value = row.name
	try {
		await action()
		aliasesRequest.reload()
	} catch {
		return
	} finally {
		busyName.value = ''
	}
}

function approve(row) {
	return runRowAction(row, () => updateRequest.submit({ name: row.name, status: 'Active' }))
}

function remove(row) {
	return runRowAction(row, () => removeRequest.submit({ name: row.name }))
}

function sourceLabel(row) {
	return row.status === 'Active' && row.source === 'Cashier pick' ? __('Learned at the counter') : ''
}
</script>

<template>
	<div class="flex flex-col gap-3">
		<Skeleton v-if="aliasesRequest.loading && !aliasesRequest.data" class="h-16 w-full rounded-4" />
		<ErrorMessage v-else-if="loadProblem" :message="loadProblem" />
		<EmptyState
			v-else-if="!aliases.length"
			compact
			icon="lucide-mic"
			:title="__('Add the names customers say for this product, like अरहर दाल or arhar daal.')"
		/>
		<ul v-else class="flex flex-col divide-y divide-outline-gray-1">
			<li v-for="row in aliases" :key="row.name" class="flex items-center gap-3 py-2">
				<div class="flex min-w-0 flex-1 flex-col gap-1">
					<p class="text-base text-ink-gray-8 [overflow-wrap:anywhere]">{{ row.alias }}</p>
					<div v-if="row.status === 'Suggested' || sourceLabel(row)" class="flex flex-wrap items-center gap-1.5">
						<Badge v-if="row.status === 'Suggested'" theme="amber" :label="__('Suggested')" />
						<span v-if="row.status === 'Suggested' && row.times_heard > 1" class="text-sm text-ink-gray-5">
							{{ __('Heard {0} times', [row.times_heard]) }}
						</span>
						<span v-if="sourceLabel(row)" class="text-sm text-ink-gray-5">{{ sourceLabel(row) }}</span>
					</div>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					<Button
						v-if="row.status === 'Suggested'"
						variant="subtle"
						:size="controlSize"
						:class="HIT_AREA"
						icon-left="lucide-check"
						:label="__('Approve')"
						:loading="busyName === row.name && updateRequest.loading"
						:disabled="Boolean(busyName)"
						@click="approve(row)"
					/>
					<Button
						variant="ghost"
						:size="controlSize"
						:class="HIT_AREA"
						icon="lucide-x"
						:tooltip="__('Remove')"
						:aria-label="__('Remove {0}', [row.alias])"
						:loading="busyName === row.name && removeRequest.loading"
						:disabled="Boolean(busyName)"
						@click="remove(row)"
					/>
				</div>
			</li>
		</ul>
		<form class="flex items-center gap-2" @submit.prevent="addAlias">
			<TextInput
				v-model="newAlias"
				class="min-w-0 flex-1"
				:size="controlSize"
				:placeholder="__('Spoken name')"
				:aria-label="__('Spoken name')"
				autocomplete="off"
				enterkeyhint="done"
			/>
			<Button
				type="submit"
				variant="subtle"
				:size="controlSize"
				:class="HIT_AREA"
				:label="__('Add')"
				:loading="addRequest.loading"
				:disabled="!newAlias.trim()"
			/>
		</form>
	</div>
</template>
