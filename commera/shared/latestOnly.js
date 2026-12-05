// One useCall that fetches again mid-response logs an AbortError, so a newer request waits for the running one.
export function latestOnly(request, send) {
	let queued = false
	return async function run() {
		if (request.loading) {
			queued = true
			return undefined
		}
		const result = await send()
		if (!queued) return result
		queued = false
		return run()
	}
}
