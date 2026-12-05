import { computed, ref, watch } from 'vue'
import { __, useMethodRead, usePlugin } from '@commera/admin'
import { CATALOG_API } from './api'
import { latestOnly } from './latestOnly'
import { categoryOptions } from './product'

const PAGE_LENGTH = 40

export function useProductSearch(posContext, searchesAll) {
	const { toast } = usePlugin()
	const search = ref('')
	const searchedText = ref('')
	const category = ref('all')
	const moreProducts = ref([])
	const productsRequest = useMethodRead(`${CATALOG_API}get_products`, {
		params: () => productParams(search.value, 0, PAGE_LENGTH),
		immediate: false,
		quiet: true,
	})
	const moreRequest = useMethodRead(`${CATALOG_API}get_products`, { immediate: false, quiet: true })
	const productLookup = useMethodRead(`${CATALOG_API}get_products`, { immediate: false })
	const loadProducts = latestOnly(productsRequest, async () => {
		const text = search.value.trim()
		await productsRequest.reload()
		return text
	})
	const queryKey = computed(() => JSON.stringify(productParams(search.value, 0, PAGE_LENGTH)))
	watch(queryKey, () => {
		moreProducts.value = []
		reload()
	})
	reload()

	const products = computed(() => {
		const firstPage = productsRequest.data?.products ?? []
		const shown = new Set(firstPage.map((product) => product.item_code))
		return [...firstPage, ...moreProducts.value.filter((product) => !shown.has(product.item_code))]
	})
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

	function productParams(text, start, length) {
		const scope = text.trim() && searchesAll.value ? 'all' : category.value
		return {
			search: text,
			item_group: ['all', 'favorites'].includes(scope) ? null : scope,
			favorites: scope === 'favorites' ? 1 : 0,
			start,
			page_length: length,
		}
	}

	// Enter can land before the debounced search has loaded, so look the text up instead of trusting the grid.
	async function searchMatches(text) {
		if (text === searchedText.value && !productsRequest.loading) return products.value
		const response = await productLookup.submit(productParams(text, 0, 2))
		return response?.products ?? []
	}

	async function findProduct(itemCode) {
		const response = await productLookup.submit({ search: itemCode, page_length: 20 })
		return response?.products?.find((candidate) => candidate.item_code === itemCode) ?? null
	}

	async function reload() {
		const text = await loadProducts()
		if (text !== undefined && !productsRequest.error) searchedText.value = text
	}

	async function loadMore() {
		if (moreRequest.loading || productsRequest.loading) return
		const key = queryKey.value
		try {
			const response = await moreRequest.submit(productParams(search.value, products.value.length, PAGE_LENGTH))
			if (key === queryKey.value) moreProducts.value = [...moreProducts.value, ...(response?.products ?? [])]
		} catch {
			toast.error(__('More products could not load'))
		}
	}

	return {
		search,
		category,
		categories,
		categoryLabel,
		productsRequest,
		moreRequest,
		products,
		emptyTitle,
		searchMatches,
		findProduct,
		loadMore,
		reload,
	}
}
