/**
 * The decoded pictures behind the textures. The browser keeps every one as it came out of the decoder, although the graphics card has its own copy. Those of models and light maps are closed as
 * soon as they are packed (squeeze.ts), all others, sheets of the effects for example, when both looks have been drawn. For the lower levels of quality they are made smaller before they get there.
 */
import * as THREE from 'three/webgpu';

const uploaded = new Set<ImageBitmap>();

/** remembers what the graphics card has got */
export function watchUploads(r: THREE.WebGPURenderer): void {
  const queue = (r.backend as any).device.queue as GPUQueue, copy = queue.copyExternalImageToTexture;
  queue.copyExternalImageToTexture = (from, to, size) => {
    copy.call(queue, from, to, size);
    if (from.source instanceof ImageBitmap) uploaded.add(from.source);
  };
}

/** Frees what has been uploaded so far, a few at a time: giving back hundreds of megabytes at once would be felt */
export async function releasePictures(): Promise<void> {
  for (const b of [...uploaded]) {
    b.close();
    uploaded.delete(b);
    if (uploaded.size % 6 === 0) await new Promise(go => setTimeout(go, 16));
  }
}

/** No side of a picture is longer than `most` from now on. The pixel pictures of the retro look stay as they are */
export function limitPictures(most: number): void {
  const loader = THREE.ImageBitmapLoader.prototype, load = loader.load;
  loader.load = function (url, done, progress, failed) {
    load.call(this, url, b => {
      const k = most / Math.max(b.width, b.height);
      if (k >= 1 || /\/retro\//.test(url)) return done?.(b);
      createImageBitmap(b, { resizeWidth: Math.round(b.width * k), resizeHeight: Math.round(b.height * k), resizeQuality: 'medium', premultiplyAlpha: 'none', colorSpaceConversion: 'none' })
        .then(small => { b.close(); done?.(small); }, failed);
    }, progress, failed);
  };
}
