// Purpose: 시험 — 개선 카드 사진 준비(꼴 가림 · HEIC · 크기 · 화소 · 풀기 실패 · 흰 바탕 칠 차례 · 두 벌 긴 변 · 물러난 품질 한 번 · 본문 잇기). 캔버스 · 풀기는 흉내다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  PHOTO_LIMITS,
  SPLIT_HEADER,
  browserDecode,
  canvasEncoder,
  fitEdge,
  headDims,
  photoLimitsOf,
  preparePhoto,
  sniffKind,
  uploadBody,
  type Bitmap,
  type PaintCanvas,
  type PaintContext,
  type PhotoLimits,
  type PrepDeps,
} from './photoPrep.ts'
import type { ImproveLimits } from './types.ts'

// ---------------------------------------------------------------- 합성 바이트

function bytes(...parts: Array<number[] | string | Uint8Array>): Uint8Array {
  const out: number[] = []
  for (const part of parts) {
    if (typeof part === 'string') for (const char of part) out.push(char.charCodeAt(0))
    else out.push(...part)
  }
  return new Uint8Array(out)
}

function be16(value: number): number[] {
  return [(value >> 8) & 0xff, value & 0xff]
}

function be32(value: number): number[] {
  return [(value >>> 24) & 0xff, (value >>> 16) & 0xff, (value >>> 8) & 0xff, value & 0xff]
}

/** 합성 JPEG 머리 — SOI · (APP 구획들) · SOF(크기) · SOS. 픽셀은 없다. */
function jpegHead(width: number, height: number, options: { app?: number[][]; sof?: number } = {}): Uint8Array {
  const app = (options.app ?? []).flat()
  const sof = [0xff, options.sof ?? 0xc0, ...be16(17), 8, ...be16(height), ...be16(width), 3, 1, 0x11, 0, 2, 0x11, 1, 3, 0x11, 1]
  return bytes([0xff, 0xd8], app, sof, [0xff, 0xda, 0, 8, 1, 1, 0, 0, 0x3f, 0])
}

function appSegment(marker: number, size: number): number[] {
  return [0xff, marker, ...be16(size + 2), ...new Array<number>(size).fill(0x41)]
}

function pngHead(width: number, height: number): Uint8Array {
  return bytes([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a], be32(13), 'IHDR', be32(width), be32(height), [8, 6, 0, 0, 0], be32(0))
}

function ftypHead(major: string, compatible: string[] = []): Uint8Array {
  const size = 16 + compatible.length * 4
  return bytes(be32(size), 'ftyp', major, be32(0), compatible.join(''))
}

function file(head: Uint8Array, total = head.length): Blob {
  const body = new Uint8Array(Math.max(total, head.length))
  body.set(head)
  return new Blob([body])
}

// ---------------------------------------------------------------- 흉내 풀기 · 굽기

type EncodeCall = { w: number; h: number; quality: number }

function fakeDeps(options: {
  width?: number
  height?: number
  decodeFails?: boolean
  size?: (call: EncodeCall) => number
  encodeFails?: boolean
}) {
  const encoded: EncodeCall[] = []
  let decoded = 0
  let closed = 0
  const deps: PrepDeps = {
    decode: () => {
      decoded += 1
      if (options.decodeFails) return Promise.reject(new Error('DRM'))
      const bitmap: Bitmap = { width: options.width ?? 4000, height: options.height ?? 3000, close: () => (closed += 1) }
      return Promise.resolve(bitmap)
    },
    encode: (_bitmap, w, h, quality) => {
      encoded.push({ w, h, quality })
      if (options.encodeFails) return Promise.reject(new Error('toBlob'))
      const size = options.size ? options.size({ w, h, quality }) : 1000
      return Promise.resolve(new Blob([new Uint8Array(size)], { type: 'image/jpeg' }))
    },
  }
  return {
    deps,
    encoded,
    get decoded() {
      return decoded
    },
    get closed() {
      return closed
    },
  }
}

const JPEG = jpegHead(4000, 3000)

// ---------------------------------------------------------------- 시험

describe('상수', () => {
  it('기본 상한 — 15MB · 5천만 화소 · 1600/400 · 2 MiB/256 KiB · 품질 0.85/0.8 · 물러난 0.7', () => {
    expect(PHOTO_LIMITS).toEqual({
      originalBytes: 15 * 1024 * 1024,
      originalPixels: 50_000_000,
      viewEdge: 1600,
      thumbEdge: 400,
      viewBytes: 2 * 1024 * 1024,
      thumbBytes: 256 * 1024,
      viewQuality: 0.85,
      thumbQuality: 0.8,
      fallbackQuality: 0.7,
    })
    expect(SPLIT_HEADER).toBe('X-Capa-Split')
  })

  it('답 limits(서버 칸 이름) → 상한, 품질은 기본값 그대로', () => {
    const answer: ImproveLimits = {
      title: 80,
      text: 2000,
      photos_per_side: 3,
      original_bytes: 9,
      original_pixels: 8,
      view_edge: 7,
      thumb_edge: 6,
      view_bytes: 5,
      thumb_bytes: 4,
    }
    expect(photoLimitsOf(answer)).toEqual({
      originalBytes: 9,
      originalPixels: 8,
      viewEdge: 7,
      thumbEdge: 6,
      viewBytes: 5,
      thumbBytes: 4,
      viewQuality: 0.85,
      thumbQuality: 0.8,
      fallbackQuality: 0.7,
    })
  })
})

describe('sniffKind', () => {
  it('JPEG · PNG 서명', () => {
    expect(sniffKind(JPEG)).toBe('jpeg')
    expect(sniffKind(pngHead(10, 10))).toBe('png')
  })

  it('HEIC — ftyp 큰 상표 heic · heix · hevc · hevx · mif1 · msf1, 또는 함께 적힌 heic 계열 상표', () => {
    const majors = ['heic', 'heix', 'hevc', 'hevx', 'mif1', 'msf1']
    expect(majors.map((major) => sniffKind(ftypHead(major)))).toEqual(majors.map(() => 'heic'))
    expect(sniffKind(ftypHead('isom', ['heic']))).toBe('heic')
  })

  it('AVIF(함께 적힌 mif1) · MP4 · GIF · 빈 것 · 짧은 것은 그 밖', () => {
    expect(sniffKind(ftypHead('avif', ['mif1', 'miaf']))).toBe('other')
    expect(sniffKind(ftypHead('isom', ['mp41']))).toBe('other')
    expect(sniffKind(bytes('GIF89a'))).toBe('other')
    expect(sniffKind(new Uint8Array())).toBe('other')
    expect(sniffKind(bytes([0xff, 0xd8]))).toBe('other')
  })
})

describe('headDims', () => {
  it('PNG IHDR · JPEG SOF(앞 APP 구획을 건너뜀 · 진행형 SOF2)', () => {
    expect(headDims(pngHead(8000, 6000))).toEqual({ width: 8000, height: 6000 })
    expect(headDims(jpegHead(4032, 3024, { app: [appSegment(0xe1, 3000), appSegment(0xe2, 500)] }))).toEqual({ width: 4032, height: 3024 })
    expect(headDims(jpegHead(640, 480, { sof: 0xc2 }))).toEqual({ width: 640, height: 480 })
  })

  it('DHT(C4)는 SOF 가 아니다 · 잘리면 · SOS 전에 없으면 null', () => {
    const dhtFirst = jpegHead(640, 480, { app: [appSegment(0xc4, 20)] })
    expect(headDims(dhtFirst)).toEqual({ width: 640, height: 480 })
    expect(headDims(jpegHead(640, 480).subarray(0, 10))).toBeNull()
    expect(headDims(bytes([0xff, 0xd8], appSegment(0xe0, 14), [0xff, 0xda, 0, 2]))).toBeNull()
    expect(headDims(ftypHead('heic'))).toBeNull()
  })
})

describe('fitEdge', () => {
  it('긴 변을 edge 안으로 — 가로 · 세로 · 작으면 그대로 · 정수 반올림 · 최소 1', () => {
    expect(fitEdge(4000, 3000, 1600)).toEqual({ w: 1600, h: 1200 })
    expect(fitEdge(3000, 4000, 1600)).toEqual({ w: 1200, h: 1600 })
    expect(fitEdge(800, 600, 1600)).toEqual({ w: 800, h: 600 })
    expect(fitEdge(1600, 1600, 1600)).toEqual({ w: 1600, h: 1600 })
    expect(fitEdge(4001, 3001, 400)).toEqual({ w: 400, h: 300 })
    expect(fitEdge(10000, 3, 400)).toEqual({ w: 400, h: 1 })
  })
})

describe('preparePhoto — 거절', () => {
  it('크기 — 상한까지는 되고 1 바이트 넘으면 size(머리 · 풀기보다 먼저)', async () => {
    const limits: PhotoLimits = { ...PHOTO_LIMITS, originalBytes: 4096 }
    const at = fakeDeps({})
    expect((await preparePhoto(file(JPEG, 4096), limits, at.deps)).ok).toBe(true)
    const over = fakeDeps({})
    expect(await preparePhoto(file(ftypHead('heic'), 4097), limits, over.deps)).toEqual({ ok: false, why: 'size' })
    expect(over.decoded).toBe(0)
  })

  it('기본 상한 15MB 를 1 바이트 넘으면 size', async () => {
    const big = fakeDeps({})
    expect(await preparePhoto(file(JPEG, 15 * 1024 * 1024 + 1), PHOTO_LIMITS, big.deps)).toEqual({ ok: false, why: 'size' })
    expect(big.decoded).toBe(0)
  })

  it('HEIC 머리 → heic, 그 밖 꼴 → format — 풀지 않는다', async () => {
    const heic = fakeDeps({})
    expect(await preparePhoto(file(ftypHead('mif1', ['heic'])), PHOTO_LIMITS, heic.deps)).toEqual({ ok: false, why: 'heic' })
    expect(await preparePhoto(file(bytes('GIF89a', new Array<number>(30).fill(0))), PHOTO_LIMITS, heic.deps)).toEqual({ ok: false, why: 'format' })
    expect(await preparePhoto(file(ftypHead('avif', ['mif1'])), PHOTO_LIMITS, heic.deps)).toEqual({ ok: false, why: 'format' })
    expect(await preparePhoto(new Blob([]), PHOTO_LIMITS, heic.deps)).toEqual({ ok: false, why: 'format' })
    expect(heic.decoded).toBe(0)
  })

  it('풀기 실패(DRM · 깨짐) · 크기 0 인 그림 → unreadable', async () => {
    const broken = fakeDeps({ decodeFails: true })
    expect(await preparePhoto(file(JPEG), PHOTO_LIMITS, broken.deps)).toEqual({ ok: false, why: 'unreadable' })
    const empty = fakeDeps({ width: 0, height: 3000 })
    expect(await preparePhoto(file(JPEG), PHOTO_LIMITS, empty.deps)).toEqual({ ok: false, why: 'unreadable' })
    expect(empty.closed).toBe(1)
  })

  it('풀린 화소 — 5천만까지는 되고 넘으면 pixels(그림은 놓는다)', async () => {
    const at = fakeDeps({ width: 10_000, height: 5_000 })
    expect((await preparePhoto(file(pngHead(1, 1)), PHOTO_LIMITS, at.deps)).ok).toBe(true)
    const over = fakeDeps({ width: 10_000, height: 5_001 })
    expect(await preparePhoto(file(pngHead(1, 1)), PHOTO_LIMITS, over.deps)).toEqual({ ok: false, why: 'pixels' })
    expect(over.closed).toBe(1)
    expect(over.encoded).toEqual([])
  })

  it('머리에 적힌 화소가 넘으면 풀지 않고 pixels — PNG IHDR · EXIF 뒤 JPEG SOF', async () => {
    const png = fakeDeps({})
    expect(await preparePhoto(file(pngHead(10_000, 5_001)), PHOTO_LIMITS, png.deps)).toEqual({ ok: false, why: 'pixels' })
    const jpeg = fakeDeps({})
    const head = jpegHead(12_000, 9_000, { app: [appSegment(0xe1, 60_000)] })
    expect(await preparePhoto(file(head), PHOTO_LIMITS, jpeg.deps)).toEqual({ ok: false, why: 'pixels' })
    expect(png.decoded + jpeg.decoded).toBe(0)
  })

  it('굽기 실패 → unreadable(그림은 놓는다)', async () => {
    const failing = fakeDeps({ encodeFails: true })
    expect(await preparePhoto(file(JPEG), PHOTO_LIMITS, failing.deps)).toEqual({ ok: false, why: 'unreadable' })
    expect(failing.closed).toBe(1)
  })
})

describe('preparePhoto — 두 벌', () => {
  it('화면용 긴 변 1600 · 품질 0.85, 미리보기 긴 변 400 · 품질 0.8 — 크기는 화면용 것', async () => {
    const wide = fakeDeps({ width: 4000, height: 3000 })
    const done = await preparePhoto(file(JPEG), PHOTO_LIMITS, wide.deps)
    expect(wide.encoded).toEqual([
      { w: 1600, h: 1200, quality: 0.85 },
      { w: 400, h: 300, quality: 0.8 },
    ])
    expect(done).toMatchObject({ ok: true, width: 1600, height: 1200 })
    expect(wide.closed).toBe(1)
    const tall = fakeDeps({ width: 3000, height: 4000 })
    await preparePhoto(file(JPEG), PHOTO_LIMITS, tall.deps)
    expect(tall.encoded.map((call) => [call.w, call.h])).toEqual([
      [1200, 1600],
      [300, 400],
    ])
    const small = fakeDeps({ width: 800, height: 600 })
    await preparePhoto(file(JPEG), PHOTO_LIMITS, small.deps)
    expect(small.encoded.map((call) => [call.w, call.h])).toEqual([
      [800, 600],
      [400, 300],
    ])
  })

  it('화면용이 2 MiB 를 넘으면 0.7 로 한 번만 더 — 들면 됨, 그래도 넘으면 too_large_after', async () => {
    const limit = PHOTO_LIMITS.viewBytes
    const retried = fakeDeps({ size: (call) => (call.w !== 1600 ? 10 : call.quality === 0.85 ? limit + 1 : limit) })
    const done = await preparePhoto(file(JPEG), PHOTO_LIMITS, retried.deps)
    expect(done.ok).toBe(true)
    expect(retried.encoded.map((call) => call.quality)).toEqual([0.85, 0.7, 0.8])
    expect(done.ok ? done.view.size : -1).toBe(limit)
    const hopeless = fakeDeps({ size: (call) => (call.w === 1600 ? limit + 1 : 10) })
    expect(await preparePhoto(file(JPEG), PHOTO_LIMITS, hopeless.deps)).toEqual({ ok: false, why: 'too_large_after' })
    expect(hopeless.encoded.map((call) => call.quality)).toEqual([0.85, 0.7])
    expect(hopeless.closed).toBe(1)
  })

  it('미리보기도 256 KiB 를 넘으면 0.7 로 한 번 더, 그래도 넘으면 too_large_after', async () => {
    const limit = PHOTO_LIMITS.thumbBytes
    const retried = fakeDeps({ size: (call) => (call.w === 400 && call.quality === 0.8 ? limit + 1 : 10) })
    expect((await preparePhoto(file(JPEG), PHOTO_LIMITS, retried.deps)).ok).toBe(true)
    expect(retried.encoded.map((call) => call.quality)).toEqual([0.85, 0.8, 0.7])
    const hopeless = fakeDeps({ size: (call) => (call.w === 400 ? limit + 1 : 10) })
    expect(await preparePhoto(file(JPEG), PHOTO_LIMITS, hopeless.deps)).toEqual({ ok: false, why: 'too_large_after' })
  })
})

describe('canvasEncoder — 흰 바탕을 먼저 칠한다', () => {
  function fakeCanvas(blob: Blob | null) {
    const calls: string[] = []
    const paint: PaintContext = {
      fillStyle: '',
      imageSmoothingEnabled: false,
      imageSmoothingQuality: 'low',
      fillRect: (x, y, w, h) => {
        calls.push(`fillRect ${paint.fillStyle} ${x} ${y} ${w} ${h}`)
      },
      drawImage: (_image, x, y, w, h) => {
        calls.push(`drawImage ${x} ${y} ${w} ${h} smooth=${paint.imageSmoothingQuality}`)
      },
    }
    const canvas: PaintCanvas = {
      width: 300,
      height: 150,
      getContext: () => paint,
      toBlob: (callback, type, quality) => {
        calls.push(`toBlob ${type} ${quality} ${canvas.width}x${canvas.height}`)
        callback(blob)
      },
    }
    return { canvas, calls }
  }

  it('흰색 칠 → 사진 그리기 → JPEG 굽기 차례, 다 구우면 캔버스를 0 으로', async () => {
    const out = new Blob([new Uint8Array(5)], { type: 'image/jpeg' })
    const { canvas, calls } = fakeCanvas(out)
    const encode = canvasEncoder(() => canvas)
    const blob = await encode({ width: 4000, height: 3000 }, 1600, 1200, 0.85)
    expect(blob).toBe(out)
    expect(calls).toEqual(['fillRect white 0 0 1600 1200', 'drawImage 0 0 1600 1200 smooth=high', 'toBlob image/jpeg 0.85 1600x1200'])
    expect([canvas.width, canvas.height]).toEqual([0, 0])
  })

  it('toBlob 빈 값 · 2D 칸 없음은 거절이고 캔버스를 놓는다', async () => {
    const empty = fakeCanvas(null)
    await expect(canvasEncoder(() => empty.canvas)({ width: 10, height: 10 }, 10, 10, 0.8)).rejects.toThrow('toBlob')
    expect([empty.canvas.width, empty.canvas.height]).toEqual([0, 0])
    const blind = fakeCanvas(null)
    blind.canvas.getContext = () => null
    await expect(canvasEncoder(() => blind.canvas)({ width: 10, height: 10 }, 10, 10, 0.8)).rejects.toThrow('2d')
    expect([blind.canvas.width, blind.canvas.height]).toEqual([0, 0])
  })

  it('PNG(알파) 사진도 같은 길 — preparePhoto 가 캔버스 굽기를 부르면 칠이 그리기보다 먼저다', async () => {
    const calls: string[] = []
    const encode = canvasEncoder(() => {
      const made = fakeCanvas(new Blob([new Uint8Array(3)], { type: 'image/jpeg' }))
      made.canvas.toBlob = (callback) => {
        calls.push(...made.calls)
        callback(new Blob([new Uint8Array(3)], { type: 'image/jpeg' }))
      }
      return made.canvas
    })
    const deps: PrepDeps = { decode: () => Promise.resolve({ width: 800, height: 600 }), encode }
    const done = await preparePhoto(file(pngHead(800, 600)), PHOTO_LIMITS, deps)
    expect(done.ok).toBe(true)
    expect(calls.filter((call) => call.startsWith('fillRect')).every((call) => call.includes(' white '))).toBe(true)
    expect(calls).toEqual([
      'fillRect white 0 0 800 600',
      'drawImage 0 0 800 600 smooth=high',
      'fillRect white 0 0 400 300',
      'drawImage 0 0 400 300 smooth=high',
    ])
  })
})

describe('uploadBody', () => {
  it('화면용 뒤에 미리보기를 이어 붙이고 split = 화면용 바이트 수', async () => {
    const view = new Blob([new Uint8Array([1, 2, 3, 4, 5])])
    const thumb = new Blob([new Uint8Array([9, 8])])
    const { body, split } = uploadBody(view, thumb)
    expect(split).toBe(5)
    expect(body.size).toBe(7)
    expect(body.type).toBe('application/octet-stream')
    expect([...new Uint8Array(await body.arrayBuffer())]).toEqual([1, 2, 3, 4, 5, 9, 8])
  })
})

describe('browserDecode', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('사진 방향을 따르는 선택(from-image)으로 푼다', async () => {
    const seen: unknown[] = []
    vi.stubGlobal('createImageBitmap', (_file: Blob, options?: unknown) => (seen.push(options), Promise.resolve({ width: 3, height: 4 })))
    expect(await browserDecode(file(JPEG))).toEqual({ width: 3, height: 4 })
    expect(seen).toEqual([{ imageOrientation: 'from-image' }])
  })

  it('낱말을 모르는 옛 브라우저(TypeError)는 선택 없이 한 번 더, 풀지 못한 사진은 그대로 실패', async () => {
    const seen: unknown[] = []
    vi.stubGlobal('createImageBitmap', (_file: Blob, options?: unknown) => {
      seen.push(options)
      return options ? Promise.reject(new TypeError('enum')) : Promise.resolve({ width: 1, height: 1 })
    })
    expect(await browserDecode(file(JPEG))).toEqual({ width: 1, height: 1 })
    expect(seen).toEqual([{ imageOrientation: 'from-image' }, undefined])
    const broken: unknown[] = []
    vi.stubGlobal('createImageBitmap', (_file: Blob, options?: unknown) => (broken.push(options), Promise.reject(new Error('깨짐'))))
    await expect(browserDecode(file(JPEG))).rejects.toThrow('깨짐')
    expect(broken).toEqual([{ imageOrientation: 'from-image' }])
  })
})
