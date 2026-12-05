<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Dialog, FormControl, Skeleton, TextInput } from 'frappe-ui'
import { __, useMethodAction, useMethodRead } from '@commera/admin'
import { TAP_HEIGHT } from '../shared/sizes'

const props = defineProps({
	walkInName: { type: String, default: '' },
	selected: { type: String, default: null },
})
const open = defineModel('open', { type: Boolean, default: false })
const emit = defineEmits(['pick'])

const CATALOG_API = 'commera_pos.api.catalog.'
const searchRequest = useMethodRead(`${CATALOG_API}search_customers`, { immediate: false })
const createRequest = useMethodAction(`${CATALOG_API}create_customer`)

const search = ref('')
const creating = ref(false)
const newCustomer = ref({ customer_name: '', mobile_no: '' })
const customers = computed(() => searchRequest.data ?? [])

watch([open, search], async ([isOpen]) => {
	if (isOpen && !creating.value) await searchRequest.submit({ search: search.value, limit: 20 })
})
watch(open, (isOpen) => {
	if (!isOpen) return
	creating.value = false
	search.value = ''
})

function startCreate() {
	const looksLikePhone = /^[+\d\s-]{6,}$/.test(search.value)
	newCustomer.value = {
		customer_name: looksLikePhone ? '' : search.value,
		mobile_no: looksLikePhone ? search.value : '',
	}
	creating.value = true
}

function pick(customer) {
	emit('pick', customer)
	open.value = false
}

async function create() {
	try {
		pick(await createRequest.submit({ ...newCustomer.value }))
	} catch {
		// The request already toasts the server's message.
	}
}
</script>

<template>
	<Dialog v-model:open="open" :title="creating ? __('New customer') : __('Customer')" size="md">
		<form v-if="creating" class="flex flex-col gap-4" @submit.prevent="create">
			<FormControl
				v-model="newCustomer.customer_name"
				size="lg"
				:label="__('Name')"
				autocomplete="off"
				required
				autofocus
			/>
			<FormControl
				v-model="newCustomer.mobile_no"
				type="tel"
				size="lg"
				inputmode="tel"
				:label="__('Phone')"
				autocomplete="off"
			/>
			<div class="flex gap-2">
				<Button
					class="flex-1"
					:class="TAP_HEIGHT"
					icon-left="lucide-arrow-left"
					:label="__('Back')"
					@click="creating = false"
				/>
				<Button
					variant="solid"
					class="flex-1"
					:class="TAP_HEIGHT"
					type="submit"
					:label="__('Create and select')"
					:loading="createRequest.loading"
					:disabled="!newCustomer.customer_name.trim()"
				/>
			</div>
		</form>

		<div v-else class="flex flex-col gap-3">
			<TextInput
				v-model="search"
				size="lg"
				type="search"
				:debounce="250"
				:placeholder="__('Search name, phone or email')"
				autocomplete="off"
				autofocus
			>
				<template #prefix>
					<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
				</template>
			</TextInput>

			<ul class="flex max-h-80 flex-col overflow-y-auto overscroll-contain">
				<li>
					<button
						type="button"
						class="flex min-h-12 w-full items-center gap-3 rounded-4 px-3 text-left touch-manipulation active:bg-surface-gray-2"
						@click="pick(null)"
					>
						<span class="lucide-store size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="min-w-0 flex-1 truncate text-base text-ink-gray-9">{{ walkInName || __('Walk-in customer') }}</span>
						<span v-if="!selected" class="lucide-check size-4 shrink-0 text-ink-gray-7" aria-hidden="true" />
					</button>
				</li>
				<template v-if="searchRequest.loading && !customers.length">
					<li v-for="index in 3" :key="index" class="px-3 py-2"><Skeleton class="h-8" /></li>
				</template>
				<li
					v-else-if="search && searchRequest.data && !customers.length"
					class="px-3 py-3 text-base text-ink-gray-5"
				>
					{{ __('No customers found') }}
				</li>
				<li v-for="customer in customers" :key="customer.name">
					<button
						type="button"
						class="flex min-h-12 w-full items-center gap-3 rounded-4 px-3 py-1.5 text-left touch-manipulation active:bg-surface-gray-2"
						@click="pick(customer)"
					>
						<span class="lucide-user-round size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
						<span class="flex min-w-0 flex-1 flex-col">
							<span class="truncate text-base text-ink-gray-9">{{ customer.customer_name }}</span>
							<span
								v-if="customer.mobile_no || customer.email_id"
								class="truncate text-sm text-ink-gray-5"
							>
								{{ customer.mobile_no || customer.email_id }}
							</span>
						</span>
						<span
							v-if="customer.name === selected"
							class="lucide-check size-4 shrink-0 text-ink-gray-7"
							aria-hidden="true"
						/>
					</button>
				</li>
			</ul>

			<Button
				:class="TAP_HEIGHT"
				icon-left="lucide-user-plus"
				:label="search ? __('Create “{0}”', [search]) : __('New customer')"
				@click="startCreate"
			/>
		</div>
	</Dialog>
</template>
