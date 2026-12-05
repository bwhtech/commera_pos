<script>
export const plugin = { label: 'Point of Sale', icon: 'shopping-cart', order: 1 }
</script>

<script setup>
import { Alert } from 'frappe-ui'
import { __ } from '@commera/admin'
</script>

<template>
	<Alert
		:title="__('Point of Sale is coming soon')"
		:description="__('Billing, held bills and shifts will open here.')"
		theme="blue"
	/>
</template>
