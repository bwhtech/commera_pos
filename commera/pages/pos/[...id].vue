<script setup>
import { __, usePage } from '@commera/admin'
import BillingScreen from '../../components/BillingScreen.vue'

const props = defineProps({ id: String })
const pageHeader = usePage()
pageHeader.setTitle(() => props.id)
pageHeader.setBreadcrumbs([{ label: __('Point of Sale'), to: 'pos' }, { label: () => props.id }])
</script>

<template>
	<BillingScreen :key="id" :bill-name="id" />
</template>
