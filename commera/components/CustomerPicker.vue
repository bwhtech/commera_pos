<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Button, FormControl, Skeleton, TextInput } from 'frappe-ui'
import { __, useMethodAction, useMethodRead } from '@commera/admin'
import { CATALOG_API } from '../shared/api'
import { FILL_LABEL, HIT_AREA, useControlSize } from '../shared/sizes'

const props = defineProps({
	walkInName: { type: String, default: '' },
	walkIn: { type: String, default: '' },
	selected: { type: String, default: null },
	mode: { type: String, default: 'search' },
	initialText: { type: String, default: '' },
})
const emit = defineEmits(['pick', 'create'])

const PHONE_PATTERN = /^[+\d\s-]{6,}$/
const controlSize = useControlSize()
const searchRequest = useMethodRead(`${CATALOG_API}search_customers`, { immediate: false })
const createRequest = useMethodAction(`${CATALOG_API}create_customer`)

const searchInput = ref(null)
const nameInput = ref(null)
const search = ref(props.initialText)
const newCustomer = ref({
	customer_name: PHONE_PATTERN.test(props.initialText) ? '' : props.initialText,
	mobile_no: PHONE_PATTERN.test(props.initialText) ? props.initialText : '',
})
const customers = computed(() => (searchRequest.data ?? []).filter((customer) => customer.name !== props.walkIn))
const searchText = computed(() => search.value.trim())
const hasExactMatch = computed(() =>
	customers.value.some(
		(customer) =>
			customer.customer_name.toLowerCase() === searchText.value.toLowerCase() ||
			customer.mobile_no === searchText.value
	)
)

watch(
	search,
	async () => {
		if (props.mode === 'search') await searchRequest.submit({ search: search.value, limit: 20 })
	},
	{ immediate: true }
)

onMounted(async () => {
	await nextTick()
	if (props.mode === 'search') searchInput.value?.focus({ preventScroll: true })
	else nameInput.value?.focus({ preventScroll: true })
})

async function create() {
	try {
		emit('pick', await createRequest.submit({ ...newCustomer.value }))
	} catch {
		// The request already toasts the server's message.
	}
}
</script>

<template>
	<form v-if="mode === 'create'" class="flex flex-col gap-4" @submit.prevent="create">
		<FormControl
			ref="nameInput"
			v-model="newCustomer.customer_name"
			:size="controlSize"
			:label="__('Name')"
			autocomplete="off"
			required
		/>
		<FormControl
			v-model="newCustomer.mobile_no"
			type="tel"
			:size="controlSize"
			inputmode="tel"
			:label="__('Phone')"
			autocomplete="off"
		/>
		<Button
			variant="solid"
			size="lg"
			class="w-full"
			type="submit"
			:label="__('Save')"
			:loading="createRequest.loading"
			:disabled="!newCustomer.customer_name.trim()"
		/>
	</form>

	<div v-else class="flex flex-col gap-3">
		<TextInput
			ref="searchInput"
			v-model="search"
			class="[&_input::-webkit-search-cancel-button]:appearance-none"
			:size="controlSize"
			type="search"
			:debounce="250"
			:placeholder="__('Search name or phone')"
			enterkeyhint="search"
			autocomplete="off"
		>
			<template #prefix>
				<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
			</template>
		</TextInput>

		<ul class="flex flex-col gap-1">
			<li>
				<Button
					variant="ghost"
					:size="controlSize"
					class="w-full"
					:class="[HIT_AREA, FILL_LABEL]"
					:aria-pressed="!selected"
					@click="emit('pick', null)"
				>
					<span class="flex w-full items-center gap-3 text-left">
						<span class="lucide-store size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate">{{ walkInName || __('Walk-in customer') }}</span>
						<span v-if="!selected" class="lucide-check size-4 shrink-0" aria-hidden="true" />
					</span>
				</Button>
			</li>
			<template v-if="searchRequest.loading && !customers.length">
				<li v-for="index in 3" :key="index" class="px-3 py-2"><Skeleton class="h-6 rounded-4" /></li>
			</template>
			<li v-for="customer in customers" :key="customer.name">
				<Button
					:variant="customer.name === selected ? 'subtle' : 'ghost'"
					:size="controlSize"
					class="w-full"
					:class="[HIT_AREA, FILL_LABEL]"
					:aria-pressed="customer.name === selected"
					@click="emit('pick', customer)"
				>
					<span class="flex w-full items-center gap-3 text-left">
						<span class="lucide-user-round size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate">{{ customer.customer_name }}</span>
						<span v-if="customer.mobile_no" class="shrink-0 text-sm font-normal tabular-nums text-ink-gray-5">
							{{ customer.mobile_no }}
						</span>
						<span v-if="customer.name === selected" class="lucide-check size-4 shrink-0" aria-hidden="true" />
					</span>
				</Button>
			</li>
			<li v-if="!hasExactMatch">
				<Button
					variant="ghost"
					:size="controlSize"
					class="w-full"
					:class="[HIT_AREA, FILL_LABEL]"
					@click="emit('create', searchText)"
				>
					<span class="flex w-full items-center gap-3 text-left">
						<span class="lucide-user-plus size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate">
							{{ searchText ? __('New customer “{0}”', [searchText]) : __('New customer') }}
						</span>
					</span>
				</Button>
			</li>
		</ul>
	</div>
</template>
