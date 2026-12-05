<script setup>
import { computed, ref } from 'vue'
import { ErrorMessage, Skeleton } from 'frappe-ui'
import { useMethodRead } from '@commera/admin'
import { errorText } from '../shared/format'

const props = defineProps({
	method: { type: String, required: true },
	params: { type: Object, required: true },
	title: { type: String, required: true },
	failedText: { type: String, required: true },
})

const frame = ref(null)
const request = useMethodRead(props.method, { params: () => props.params, quiet: true })

const printDocument = computed(() => {
	const printed = request.data
	if (!printed) return ''
	return `<!doctype html><html><head><meta charset="utf-8"><style>${printed.style || ''}</style><style>body{margin:0;padding:8px 0;background:#fff;color:#000}</style></head><body>${printed.html}</body></html>`
})
const ready = computed(() => Boolean(printDocument.value))

function fitToPaper() {
	const body = frame.value?.contentDocument?.body
	if (body) frame.value.style.height = `${body.scrollHeight}px`
}

function print() {
	frame.value?.contentWindow?.print()
}

defineExpose({ print, ready })
</script>

<template>
	<div class="flex min-h-0 justify-center overflow-y-auto overscroll-contain rounded-6 bg-surface-gray-2 p-4 max-sm:p-2">
		<Skeleton v-if="request.loading && !printDocument" class="h-64 w-[80mm] max-w-full rounded-3" />
		<ErrorMessage v-else-if="request.error" class="m-auto" :message="errorText(request.error) || failedText" />
		<iframe
			v-else
			ref="frame"
			class="h-64 w-[80mm] max-w-full shrink-0 rounded-3 shadow-sm"
			sandbox="allow-same-origin allow-modals"
			:title="title"
			:srcdoc="printDocument"
			@load="fitToPaper"
		/>
	</div>
</template>
