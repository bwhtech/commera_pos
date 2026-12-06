<script setup>
import { defineAsyncComponent, ref } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { cameraScanning } from '../shared/feedback'
import { HIT_AREA, useControlSize } from '../shared/sizes'
import { useListPhoto, useVoiceOrder } from '../shared/voiceOrder'
import CategoryTabs from './CategoryTabs.vue'
import ListPhotoView from './ListPhotoView.vue'
import ProductGrid from './ProductGrid.vue'
import SearchBar from './SearchBar.vue'
import VoiceStrip from './VoiceStrip.vue'

const BarcodeScanner = defineAsyncComponent(() => import('./BarcodeScanner.vue'))

const props = defineProps({
	catalog: { type: Object, required: true },
	posContext: { type: Object, default: null },
	contextLoading: { type: Boolean, default: false },
	phone: { type: Boolean, default: false },
	shiftOutdated: { type: Boolean, default: false },
	loading: { type: Boolean, default: false },
	busy: { type: Boolean, default: false },
	scanPaused: { type: Boolean, default: false },
	scan: { type: Function, required: true },
	addVoiceLines: { type: Function, required: true },
	flashedItem: { type: String, default: null },
	formatMoney: { type: Function, required: true },
})
const emit = defineEmits(['close-shift', 'menu', 'submit', 'select', 'hold'])
const controlSize = useControlSize()
const searchBar = ref(null)
const { photoPanelOpen } = useListPhoto()
const voice = useVoiceOrder({ addLines: (lines, source) => props.addVoiceLines(lines, source) })

function searchPick(pick) {
	props.catalog.search.value = voice.takePick(pick)
}

defineExpose({
	focus: () => searchBar.value?.focus(),
	clear: () => searchBar.value?.clear(),
	speak: () => voice.toggle(),
	readPhoto: (file) => voice.readPhoto(file),
})
</script>

<template>
	<div class="relative flex min-h-0 min-w-0 flex-1 flex-col">
		<div
			class="flex min-h-0 min-w-0 flex-1 flex-col gap-3 transition-opacity max-sm:gap-0"
			:class="loading ? 'opacity-60' : ''"
			:inert="busy"
			:aria-busy="busy"
		>
			<div
				v-if="shiftOutdated"
				class="flex items-center gap-3 rounded-6 bg-surface-amber-2 px-4 py-2 max-sm:mx-3 max-sm:mt-2"
				role="alert"
			>
				<span class="lucide-triangle-alert size-5 shrink-0 text-ink-amber-8" aria-hidden="true" />
				<span class="flex-1 text-base font-medium text-ink-amber-8">
					{{ __('This shift is from an earlier day') }}
				</span>
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					:label="__('Close shift')"
					@click="emit('close-shift')"
				/>
			</div>
			<SearchBar
				ref="searchBar"
				v-model="catalog.search.value"
				class="max-sm:px-3 max-sm:py-1.5"
				:scanning="cameraScanning"
				:listening="voice.recording.value"
				:reading="voice.reading.value"
				:reading-photo="voice.readingPhoto.value"
				:phone="phone"
				:level="voice.level.value"
				@submit="emit('submit', $event)"
				@camera="cameraScanning = !cameraScanning"
				@voice="voice.toggle"
				@photo="voice.readPhoto"
				@cancel-photo="voice.cancelPhoto"
			>
				<Button
					v-if="phone"
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					:aria-label="
						catalog.categoryLabel.value ? __('Menu, showing {0}', [catalog.categoryLabel.value]) : __('Menu')
					"
					@click="emit('menu')"
				>
					<template #icon>
						<span class="lucide-menu size-5" aria-hidden="true" />
						<span
							v-if="catalog.categoryLabel.value"
							class="absolute end-1.5 top-1.5 size-2 rounded-full bg-surface-gray-9"
							aria-hidden="true"
						/>
					</template>
				</Button>
			</SearchBar>
			<VoiceStrip
				class="max-sm:mx-3 max-sm:mb-1.5"
				:picks="voice.picks.value"
				:transcript="voice.transcript.value"
				:problem="voice.problem.value"
				@pick="searchPick"
				@skip="voice.skipPick"
				@dismiss="voice.dismiss"
				@dismiss-problem="voice.problem.value = ''"
			/>
			<div v-if="phone && catalog.categoryLabel.value && !catalog.search.value.trim()" class="flex px-3 pb-1.5">
				<Button
					variant="subtle"
					:size="controlSize"
					:class="HIT_AREA"
					icon-right="lucide-x"
					:aria-label="__('Showing {0}, show all', [catalog.categoryLabel.value])"
					@click="catalog.category.value = 'all'"
				>
					{{ catalog.categoryLabel.value }}
				</Button>
			</div>
			<BarcodeScanner
				v-if="cameraScanning"
				class="max-sm:mx-3 max-sm:mb-2"
				:scan="scan"
				:paused="scanPaused"
				@close="cameraScanning = false"
			/>
			<div v-if="photoPanelOpen" class="flex min-h-0 flex-1 flex-col gap-2">
				<div class="flex items-center justify-between gap-2">
					<h2 class="text-lg font-semibold text-ink-gray-9">{{ __('List photo') }}</h2>
					<Button
						variant="subtle"
						:size="controlSize"
						:class="HIT_AREA"
						icon-left="lucide-x"
						:label="__('Close')"
						@click="photoPanelOpen = false"
					/>
				</div>
				<ListPhotoView />
			</div>
			<template v-else>
			<CategoryTabs
				v-if="!phone"
				v-model="catalog.category.value"
				:item-groups="posContext?.item_groups ?? []"
				:has-favorites="Boolean(posContext?.favorites_item_group)"
				:loading="contextLoading"
			/>
			<ProductGrid
				:products="catalog.products.value"
				:total="catalog.productsRequest.data?.total ?? 0"
				:loading="catalog.productsRequest.loading"
				:loading-more="catalog.moreRequest.loading"
				:failed="Boolean(catalog.productsRequest.error)"
				:format-money="formatMoney"
				:flashed-item="flashedItem"
				:empty-title="catalog.emptyTitle.value"
				@select="emit('select', $event)"
				@hold="emit('hold', $event)"
				@load-more="catalog.loadMore"
				@retry="catalog.reload()"
			/>
			</template>
		</div>
	</div>
</template>
