// Purpose: 개선 카드 사진 준비 — 머리로 꼴을 가리고(HEIC 거절) 화면용 · 미리보기 두 벌 JPEG 으로 줄여 한 본문으로 잇는다.
// 원본 바이트는 서버로 보내지 않는다 — 브라우저가 풀어(createImageBitmap · 사진 방향 따름) 캔버스 두 벌(긴 변 1600 · 400)에 흰 바탕을
// 먼저 칠하고(PNG 투명 → 흰색) JPEG 으로 굽는다. 위치 정보(EXIF)는 캔버스를 지나며 빠지고, 서버도 다시 걷는다.
// 차례: 크기 → 머리(HEIC · 그 밖 꼴) → 머리에 적힌 화소 → 풀기 → 풀린 화소 → 두 벌 굽기(넘치면 물러난 품질로 한 번 더).
// 머리에 적힌 화소(PNG IHDR · JPEG SOF)를 풀기 전에 보는 것은 큰 사진을 풀다 탭 메모리가 넘치지 않게 하려는 것이다 — 머리에서 못
// 읽으면 풀린 크기로 같은 상한을 본다.
import type { ImproveLimits } from './types.ts'

/** 기본 상한 — 화면은 답 `limits`(photoLimitsOf)를 넘겨 쓴다. 바이트 · 화소 · 긴 변 px · JPEG 품질(0 ~ 1). */
export const PHOTO_LIMITS = {
  originalBytes: 15 * 1024 * 1024,
  originalPixels: 50_000_000,
  viewEdge: 1600,
  thumbEdge: 400,
  viewBytes: 2 * 1024 * 1024,
  thumbBytes: 256 * 1024,
  viewQuality: 0.85,
  thumbQuality: 0.8,
  fallbackQuality: 0.7,
} as const
export type PhotoLimits = { -readonly [K in keyof typeof PHOTO_LIMITS]: number }
/** 사진 올리기 본문의 화면용 바이트 수 머리(서버 improve_gate.SPLIT_HEADER). */
export const SPLIT_HEADER = 'X-Capa-Split'

export type PhotoKind = 'jpeg' | 'png' | 'heic' | 'other'
/** 거절 사유 — 답 `notices`(ImprovePhotoNotices)의 칸 이름과 같다. */
export type PrepFailure = 'heic' | 'format' | 'unreadable' | 'size' | 'pixels' | 'too_large_after'
/** 됨이면 두 벌 JPEG 과 화면용 크기(px), 아니면 거절 사유. */
export type Prepared =
  | { ok: true; view: Blob; thumb: Blob; width: number; height: number }
  | { ok: false; why: PrepFailure }
export type Bitmap = { width: number; height: number; close?: () => void }
export type PrepDeps = {
  /** 기본: createImageBitmap(file, { imageOrientation: 'from-image' }). */
  decode: (file: Blob) => Promise<Bitmap>
  /** 기본: 캔버스(흰 바탕을 먼저 칠함 — 알파) → toBlob('image/jpeg', quality). */
  encode: (bitmap: Bitmap, w: number, h: number, quality: number) => Promise<Blob>
}

/** 굽기에 쓰는 2D 칸 — CanvasRenderingContext2D 의 쓰는 몫만(시험은 흉내를 넘긴다). */
export type PaintContext = {
  fillStyle: string | CanvasGradient | CanvasPattern
  imageSmoothingEnabled: boolean
  imageSmoothingQuality: ImageSmoothingQuality
  fillRect(x: number, y: number, w: number, h: number): void
  drawImage(image: CanvasImageSource, dx: number, dy: number, dw: number, dh: number): void
}
/** 굽기에 쓰는 캔버스 — HTMLCanvasElement 의 쓰는 몫만. */
export type PaintCanvas = {
  width: number
  height: number
  getContext(kind: '2d'): PaintContext | null
  toBlob(callback: (blob: Blob | null) => void, type: string, quality: number): void
}

/** 꼴을 가리는 앞 바이트 수. */
const HEAD_BYTES = 32
/** 머리에 적힌 크기를 찾는 앞부분 — JPEG 은 APP 구획(EXIF · ICC 등) 뒤 SOF 까지 훑는다. 그 안에 없으면 풀린 크기로 본다. */
const DIMS_SCAN_BYTES = 512 * 1024
/** 투명한 곳을 덮는 바탕(사진 자료의 바탕이지 화면 색이 아니다 — JPEG 에는 투명이 없다). */
const PHOTO_BACKGROUND = 'white'
const JPEG_TYPE = 'image/jpeg'
const BODY_TYPE = 'application/octet-stream'

const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a] as const
/** HEIF 계열 ftyp 상표 — 큰 상표가 이것이면 HEIC 다(mif1 · msf1 은 HEIF 그림 · 묶음의 바탕 상표). */
const HEIC_MAJOR = new Set(['heic', 'heix', 'heim', 'heis', 'hevc', 'hevx', 'hevm', 'hevs', 'mif1', 'msf1'])
/** 함께 적힌 상표에서 HEIC 로 보는 것 — mif1 · msf1 은 AVIF 도 싣으므로 여기서는 뺀다(AVIF 는 「그 밖 꼴」). */
const HEIC_COMPATIBLE = new Set(['heic', 'heix', 'heim', 'heis', 'hevc', 'hevx', 'hevm', 'hevs'])

function byteAt(bytes: Uint8Array, index: number): number {
  return bytes[index] ?? -1
}

function ascii(bytes: Uint8Array, start: number, length: number): string {
  let text = ''
  for (let index = start; index < start + length; index += 1) {
    const byte = bytes[index]
    if (byte === undefined) return ''
    text += String.fromCharCode(byte)
  }
  return text
}

function u16(bytes: Uint8Array, index: number): number {
  return (byteAt(bytes, index) << 8) | byteAt(bytes, index + 1)
}

function u32(bytes: Uint8Array, index: number): number {
  return u16(bytes, index) * 0x10000 + u16(bytes, index + 2)
}

/** 앞 32바이트로 꼴을 가린다 — FF D8 FF → jpeg, PNG 서명 → png, ftyp + heic|heix|hevc|hevx|mif1|msf1 → heic. */
export function sniffKind(head: Uint8Array): PhotoKind {
  if (byteAt(head, 0) === 0xff && byteAt(head, 1) === 0xd8 && byteAt(head, 2) === 0xff) return 'jpeg'
  if (PNG_SIGNATURE.every((byte, index) => byteAt(head, index) === byte)) return 'png'
  if (ascii(head, 4, 4) === 'ftyp') {
    if (HEIC_MAJOR.has(ascii(head, 8, 4))) return 'heic'
    const boxEnd = Math.min(u32(head, 0), HEAD_BYTES, head.length)
    for (let start = 16; start + 4 <= boxEnd; start += 4) {
      if (HEIC_COMPATIBLE.has(ascii(head, start, 4))) return 'heic'
    }
  }
  return 'other'
}

/** JPEG 의 SOF(크기를 적는 구획) 마커 — C4(DHT) · C8(JPG) · CC(DAC) 는 SOF 가 아니다. */
function isSof(marker: number): boolean {
  return marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc
}

/** 마커 다음에 길이가 없는 홀로 선 마커(TEM · RST0 ~ 7 · SOI). */
function isStandalone(marker: number): boolean {
  return marker === 0x01 || (marker >= 0xd0 && marker <= 0xd8)
}

function jpegDims(bytes: Uint8Array): { width: number; height: number } | null {
  let at = 2
  while (at + 4 <= bytes.length) {
    if (byteAt(bytes, at) !== 0xff) return null
    let marker = byteAt(bytes, at + 1)
    while (marker === 0xff && at + 2 < bytes.length) {
      at += 1
      marker = byteAt(bytes, at + 1)
    }
    if (isStandalone(marker)) {
      at += 2
      continue
    }
    if (marker === 0xd9 || marker === 0xda || marker < 0) return null
    const length = u16(bytes, at + 2)
    if (length < 2) return null
    if (isSof(marker)) {
      if (at + 9 > bytes.length) return null
      const height = u16(bytes, at + 5)
      const width = u16(bytes, at + 7)
      return width > 0 && height > 0 ? { width, height } : null
    }
    at += 2 + length
  }
  return null
}

/** 머리에 적힌 크기(px) — PNG 는 IHDR, JPEG 은 SOF. 못 읽으면(잘림 · 꼴 어긋남 · SOF 높이 0) null. */
export function headDims(bytes: Uint8Array): { width: number; height: number } | null {
  const kind = sniffKind(bytes.subarray(0, HEAD_BYTES))
  if (kind === 'png') {
    if (ascii(bytes, 12, 4) !== 'IHDR') return null
    const width = u32(bytes, 16)
    const height = u32(bytes, 20)
    return width > 0 && height > 0 ? { width, height } : null
  }
  if (kind === 'jpeg') return jpegDims(bytes)
  return null
}

/** 긴 변을 edge 안으로(작으면 그대로) — 정수 반올림, 최소 1. */
export function fitEdge(w: number, h: number, edge: number): { w: number; h: number } {
  const width = Number.isFinite(w) && w > 0 ? w : 1
  const height = Number.isFinite(h) && h > 0 ? h : 1
  const long = Math.max(width, height)
  const scale = long > edge ? edge / long : 1
  return { w: Math.max(1, Math.round(width * scale)), h: Math.max(1, Math.round(height * scale)) }
}

/** 답 `limits`(서버 칸 이름) → 사진 준비 상한. JPEG 품질은 서버가 정하지 않아 기본값 그대로다. */
export function photoLimitsOf(limits: ImproveLimits): PhotoLimits {
  return {
    ...PHOTO_LIMITS,
    originalBytes: limits.original_bytes,
    originalPixels: limits.original_pixels,
    viewEdge: limits.view_edge,
    thumbEdge: limits.thumb_edge,
    viewBytes: limits.view_bytes,
    thumbBytes: limits.thumb_bytes,
  }
}

/** 캔버스로 굽는 encode — 흰 바탕 → 사진 → JPEG. 다 구우면 캔버스 크기를 0 으로 돌려 메모리를 놓는다(휴대폰 브라우저의 캔버스 총량). */
export function canvasEncoder(makeCanvas: () => PaintCanvas = () => document.createElement('canvas')): PrepDeps['encode'] {
  return (bitmap, w, h, quality) =>
    new Promise<Blob>((resolve, reject) => {
      const canvas = makeCanvas()
      const release = () => {
        canvas.width = 0
        canvas.height = 0
      }
      try {
        canvas.width = w
        canvas.height = h
        const paint = canvas.getContext('2d')
        if (!paint) throw new Error('2d')
        paint.fillStyle = PHOTO_BACKGROUND
        paint.fillRect(0, 0, w, h)
        paint.imageSmoothingEnabled = true
        paint.imageSmoothingQuality = 'high'
        paint.drawImage(bitmap as unknown as CanvasImageSource, 0, 0, w, h)
        canvas.toBlob(
          (blob) => {
            release()
            if (blob) resolve(blob)
            else reject(new Error('toBlob'))
          },
          JPEG_TYPE,
          quality,
        )
      } catch (error) {
        release()
        reject(error instanceof Error ? error : new Error('encode'))
      }
    })
}

/** 브라우저 풀기 — 사진 방향(EXIF Orientation)을 따른 크기 · 그림. `from-image` 낱말을 모르는 옛 브라우저(TypeError)는 선택 없이 한 번
 *  더 푼다(그때는 그 브라우저의 기본 방향). 풀지 못한 사진(DOMException 등)은 그대로 실패다. */
export async function browserDecode(file: Blob): Promise<Bitmap> {
  try {
    return await createImageBitmap(file, { imageOrientation: 'from-image' })
  } catch (error) {
    if (!(error instanceof TypeError) || typeof createImageBitmap !== 'function') throw error
    return createImageBitmap(file)
  }
}

const BROWSER_DEPS: PrepDeps = { decode: browserDecode, encode: canvasEncoder() }

/** 한 벌 굽기 — 상한을 넘으면 물러난 품질로 한 번 더, 그래도 넘으면 null. */
async function encodeWithin(
  deps: PrepDeps,
  bitmap: Bitmap,
  size: { w: number; h: number },
  quality: number,
  fallback: number,
  maxBytes: number,
): Promise<Blob | null> {
  const first = await deps.encode(bitmap, size.w, size.h, quality)
  if (first.size <= maxBytes) return first
  const second = await deps.encode(bitmap, size.w, size.h, fallback)
  return second.size <= maxBytes ? second : null
}

function refused(why: PrepFailure): Prepared {
  return { ok: false, why }
}

/** 차례: 크기(size) → 머리(heic · format) → 풀기(unreadable) → 화소(pixels) → 두 벌 짓기 → 화면용이 viewBytes 를 넘으면
 *  fallbackQuality 로 한 번 더 → 그래도 넘으면 too_large_after. 미리보기도 thumbBytes 로 같은 길을 간다. 머리에 적힌 화소가 상한을
 *  넘으면 풀지 않고 pixels 다. 굽기가 실패하면(캔버스 없음 · toBlob 빈 값) unreadable 이다. */
export async function preparePhoto(file: Blob, limits: PhotoLimits = PHOTO_LIMITS, deps: PrepDeps = BROWSER_DEPS): Promise<Prepared> {
  if (file.size > limits.originalBytes) return refused('size')
  let head: Uint8Array
  try {
    head = new Uint8Array(await file.slice(0, DIMS_SCAN_BYTES).arrayBuffer())
  } catch {
    return refused('unreadable')
  }
  const kind = sniffKind(head.subarray(0, HEAD_BYTES))
  if (kind === 'heic') return refused('heic')
  if (kind !== 'jpeg' && kind !== 'png') return refused('format')
  const told = headDims(head)
  if (told && told.width * told.height > limits.originalPixels) return refused('pixels')
  let bitmap: Bitmap
  try {
    bitmap = await deps.decode(file)
  } catch {
    return refused('unreadable')
  }
  try {
    const { width, height } = bitmap
    if (!(Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0)) return refused('unreadable')
    if (width * height > limits.originalPixels) return refused('pixels')
    const viewSize = fitEdge(width, height, limits.viewEdge)
    const thumbSize = fitEdge(width, height, limits.thumbEdge)
    const view = await encodeWithin(deps, bitmap, viewSize, limits.viewQuality, limits.fallbackQuality, limits.viewBytes)
    if (!view) return refused('too_large_after')
    const thumb = await encodeWithin(deps, bitmap, thumbSize, limits.thumbQuality, limits.fallbackQuality, limits.thumbBytes)
    if (!thumb) return refused('too_large_after')
    return { ok: true, view, thumb, width: viewSize.w, height: viewSize.h }
  } catch {
    return refused('unreadable')
  } finally {
    bitmap.close?.()
  }
}

/** 화면용 + 미리보기를 한 본문으로 — split = view.size(머리 SPLIT_HEADER 에 싣는다). */
export function uploadBody(view: Blob, thumb: Blob): { body: Blob; split: number } {
  return { body: new Blob([view, thumb], { type: BODY_TYPE }), split: view.size }
}
