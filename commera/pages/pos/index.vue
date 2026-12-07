<script>
export const plugin = { label: 'Point of Sale', icon: 'shopping-cart', order: 1, fullscreen: 'mobile', collapseSidebar: true }
</script>

<script setup>
import { __, usePage } from '@commera/admin'
import BillingScreen from '../../components/BillingScreen.vue'

const pageHeader = usePage()
pageHeader.setTitle(__('Point of Sale'))
pageHeader.setBreadcrumbs([])
</script>

<template>
	<BillingScreen />
</template>
