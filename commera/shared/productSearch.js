import { computed, ref, watch } from 'vue'
import { __, useMethodRead } from '@commera/admin'
import { CATALOG_API } from './api'
import { categoryOptions } from './product'

const PAGE_LENGTH = 40

export function useProductSearch(posContext, searchesAll) {
	const search = ref('')
	const searchedText = ref(null)
	const category = ref('all')
	const pageLength = ref(PAGE_LENGTH)
	const productsRequest = useMethodRead(`${CATALOG_API}get_products`, {
		params: () => productParams(search.value, pageLength.value),
		refetch: true,
		quiet: true,
		onSuccess: () => (searchedText.value = search.value.trim()),
	})
	const productLookup = useMethodRead(`${CATALOG_API}get_products`, { immediate: false })
	watch([search, category], () => (pageLength.value = PAGE_LENGTH))

	const products = computed(() => productsRequest.data?.products ?? [])
	const categories = computed(() =>
		categoryOptions(posContext.value?.item_groups ?? [], Boolean(posContext.value?.favorites_item_group))
	)
	const categoryLabel = computed(() =>
		category.value === 'all' ? '' : (categories.value.find((option) => option.value === category.value)?.label ?? '')
	)
	const emptyTitle = computed(() => {
		if (search.value.trim()) return __('No products match “{0}”', [search.value.trim()])
		if (category.value === 'favorites') return __('No favorites yet')
		const group = posContext.value?.item_groups?.find((itemGroup) => itemGroup.name === category.value)
		return group ? __('No products in {0}', [group.label]) : __('No products yet')
	})

	function productParams(text, length) {
		const scope = text.trim() && searchesAll.value ? 'all' : category.value
		return {
			search: text,
			item_group: ['all', 'favorites'].includes(scope) ? null : scope,
			favorites: scope === 'favorites' ? 1 : 0,
			start: 0,
			page_length: length,
		}
	}

	// Enter can land before the debounced search has loaded, so look the text up instead of trusting the grid.
	async function searchMatches(text) {
		if (text === searchedText.value && !productsRequest.loading) return products.value
		const response = await productLookup.submit(productParams(text, 2))
		return response?.products ?? []
	}

	async function findProduct(itemCode) {
		const response = await productLookup.submit({ search: itemCode, page_length: 20 })
		return response?.products?.find((candidate) => candidate.item_code === itemCode) ?? null
	}

	function loadMore() {
		pageLength.value += PAGE_LENGTH
	}

	return {
		search,
		category,
		categories,
		categoryLabel,
		productsRequest,
		products,
		emptyTitle,
		searchMatches,
		findProduct,
		loadMore,
	}
}
