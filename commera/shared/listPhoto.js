const MAX_SIDE = 1600
const JPEG_QUALITY = 0.8

// Phone photos are 3–12 MB; 1600 px keeps handwriting readable and the upload near 250 KB.
export async function shrinkPhoto(file) {
	const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
	const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height))
	const canvas = document.createElement('canvas')
	canvas.width = Math.round(bitmap.width * scale)
	canvas.height = Math.round(bitmap.height * scale)
	canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height)
	bitmap.close()
	return await new Promise((resolve, reject) => {
		canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('encode failed'))), 'image/jpeg', JPEG_QUALITY)
	})
}
