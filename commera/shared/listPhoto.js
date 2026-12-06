const MAX_SIDE = 1600
const JPEG_QUALITY = 0.8
const CHECK_SIDE = 512
// Measured on real lists (voice-lab/photo): sharp photos score ~570, a blur the model still reads 60–136,
// and one it misreads (26 of 55 items) under 20. Lists stay readable down to ~30% light.
const MIN_SHARPNESS = 40
const MIN_BRIGHTNESS = 25

// Phone photos are 3–12 MB; 1600 px keeps handwriting readable and the upload near 250 KB.
export async function shrinkPhoto(file) {
	const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
	const quality = measurePhoto(bitmap)
	const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height))
	const canvas = document.createElement('canvas')
	canvas.width = Math.round(bitmap.width * scale)
	canvas.height = Math.round(bitmap.height * scale)
	canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height)
	bitmap.close()
	const blob = await new Promise((resolve, reject) => {
		canvas.toBlob((result) => (result ? resolve(result) : reject(new Error('encode failed'))), 'image/jpeg', JPEG_QUALITY)
	})
	return { blob, ...quality }
}

function measurePhoto(bitmap) {
	const scale = CHECK_SIDE / Math.max(bitmap.width, bitmap.height)
	const width = Math.round(bitmap.width * scale)
	const height = Math.round(bitmap.height * scale)
	const canvas = document.createElement('canvas')
	canvas.width = width
	canvas.height = height
	const context = canvas.getContext('2d', { willReadFrequently: true })
	context.drawImage(bitmap, 0, 0, width, height)
	const pixels = context.getImageData(0, 0, width, height).data
	const gray = new Float32Array(width * height)
	let brightness = 0
	for (let index = 0; index < gray.length; index++) {
		gray[index] = 0.299 * pixels[index * 4] + 0.587 * pixels[index * 4 + 1] + 0.114 * pixels[index * 4 + 2]
		brightness += gray[index]
	}
	// Variance of the Laplacian: edges of the handwriting fade as the photo blurs.
	let sum = 0
	let sumOfSquares = 0
	let count = 0
	for (let y = 1; y < height - 1; y++) {
		for (let x = 1; x < width - 1; x++) {
			const at = y * width + x
			const edge = 4 * gray[at] - gray[at - 1] - gray[at + 1] - gray[at - width] - gray[at + width]
			sum += edge
			sumOfSquares += edge * edge
			count++
		}
	}
	const sharpness = sumOfSquares / count - (sum / count) ** 2
	return { blurry: sharpness < MIN_SHARPNESS, dark: brightness / gray.length < MIN_BRIGHTNESS }
}
