<script setup>
import { __ } from '@commera/admin'
import { useListPhoto } from '../shared/voiceOrder'

const { listPhoto } = useListPhoto()
</script>

<template>
	<div class="min-h-0 flex-1 overflow-auto overscroll-contain">
		<img
			v-if="listPhoto"
			:src="listPhoto.url"
			:alt="__('Photo of the customer list')"
			class="w-full rounded-6 object-contain"
		/>
	</div>
</template>
