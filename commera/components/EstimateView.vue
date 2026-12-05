<script setup>
import { ref } from 'vue'
import { Button } from 'frappe-ui'
import { __ } from '@commera/admin'
import { BILL_API } from '../shared/api'
import { HIT_AREA, KEYPAD_KEY } from '../shared/sizes'
import PrintPreview from './PrintPreview.vue'

defineProps({ billName: { type: String, required: true } })

const preview = ref(null)
</script>

<template>
	<div class="flex min-h-0 flex-col gap-3">
		<PrintPreview
			ref="preview"
			class="min-h-0 flex-1"
			:method="`${BILL_API}get_estimate_html`"
			:params="{ name: billName }"
			:title="__('Estimate {0}', [billName])"
			:failed-text="__('The estimate could not be loaded.')"
		/>
		<Button
			variant="solid"
			size="lg"
			class="w-full shrink-0"
			:class="[HIT_AREA, KEYPAD_KEY]"
			icon-left="lucide-printer"
			:label="__('Print')"
			:disabled="!preview?.ready"
			@click="preview.print()"
		/>
	</div>
</template>
