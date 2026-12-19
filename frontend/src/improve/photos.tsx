// Purpose: 카드 창 사진 칸 — 전 · 후 사진 줄(첫 장이 대표 · 누르면 화면용 판을 크게), 올리기 전 고른 사진, 뺀 사진과 「되살리기」. 서버 사진은 loadPhoto(동시 상한)로 받고 내려가면 객체 주소를 놓으며, 못 받으면(중단 밖) 부르는 쪽에 알린다.
import { useEffect, useRef, useState } from 'react'
import { Button } from '../ui/kit/Button.tsx'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { loadPhoto } from './api.ts'
import { CARD_TEXT } from './cardText.ts'
import type { ImprovePhotoRef, ImproveRemovedPhoto } from './types.ts'

/** 올리기 전에 고른 사진(넣기 꼴 — 저장한 뒤 차례로 올린다). */
export type StagedPhoto = { id: string; view: Blob; thumb: Blob }

/** 사진을 못 받았을 때(두 번째 503 · 끊김 — 중단 밖) 부르는 쪽 일 — 칸은 빈 채 두고 알림은 부르는 쪽이 낸다. */
export type PhotoFail = (() => void) | undefined

/** 서버 사진 주소(API_PREFIX 를 뺀 꼴)를 받아 객체 주소로 — 주소가 바뀌거나 내려가면 놓는다. 못 받으면 `onFail`. 3D 작은 창(PinWindow)도 이 하나를 쓴다. */
export function usePhoto(path: string | null, onFail?: PhotoFail): string | null {
  const [url, setUrl] = useState<string | null>(null)
  const failRef = useRef(onFail)
  useEffect(() => {
    failRef.current = onFail
  })
  useEffect(() => {
    if (!path) return
    const control = new AbortController()
    let made: string | null = null
    void loadPhoto(path, control.signal).then((got) => {
      if (control.signal.aborted) {
        if (got) URL.revokeObjectURL(got)
        return
      }
      made = got
      setUrl(got)
      if (!got) failRef.current?.()
    })
    return () => {
      control.abort()
      if (made) URL.revokeObjectURL(made)
      setUrl(null)
    }
  }, [path])
  return url
}

/** 올리기 전 사진 — 객체 주소를 그림 칸에 바로 꽂고 내려가면 놓는다. */
function BlobPicture(props: { blob: Blob; alt: string }) {
  const node = useRef<HTMLImageElement>(null)
  useEffect(() => {
    const made = URL.createObjectURL(props.blob)
    if (node.current) node.current.src = made
    return () => URL.revokeObjectURL(made)
  }, [props.blob])
  return <img ref={node} className="imp-photo-img" alt={props.alt} draggable={false} />
}

function Picture(props: { url: string | null; alt?: string }) {
  return props.url ? <img className="imp-photo-img" src={props.url} alt={props.alt ?? ''} draggable={false} /> : <span className="imp-photo-img" aria-hidden="true" />
}

function ServerTile(props: { photo: ImprovePhotoRef; name: string; lead: boolean; onOpen: () => void; onFail?: PhotoFail }) {
  const url = usePhoto(props.photo.thumb, props.onFail)
  return (
    <button type="button" className="imp-photo" data-lead={props.lead || undefined} aria-label={props.name} onClick={props.onOpen}>
      <Picture url={url} />
    </button>
  )
}

function StagedTile(props: { photo: StagedPhoto; name: string; lead: boolean }) {
  return (
    <span className="imp-photo" data-lead={props.lead || undefined}>
      <BlobPicture blob={props.photo.thumb} alt={props.name} />
    </span>
  )
}

function Big(props: { path: string; onFail?: PhotoFail }) {
  const url = usePhoto(props.path, props.onFail)
  return (
    <div className="imp-photo-big">
      <Picture url={url} />
    </div>
  )
}

/** 한쪽(전 · 후) 사진 줄 — 서버 사진 뒤에 올리기 전 사진. 빼기 단추는 `onRemove` · `onDrop` 을 준 쪽만 선다. */
export function PhotoRow(props: {
  label: string
  photos: readonly ImprovePhotoRef[]
  staged?: readonly StagedPhoto[] | undefined
  onRemove?: ((pid: number) => void) | undefined
  onDrop?: ((id: string) => void) | undefined
  busy?: boolean | undefined
  /** 칸 곁 거부 글 — index 가 있으면 그 사진 곁, 없으면 줄 곁. */
  refuse?: { index: number | null; text: string } | null | undefined
  testId?: string | undefined
  /** 서버 사진을 못 받았을 때 — 부르는 쪽이 알림(IM-09)을 낸다. */
  onFail?: PhotoFail
}) {
  const [shown, setShown] = useState<number | null>(null)
  const staged = props.staged ?? []
  const viewing = shown === null ? null : (props.photos[shown] ?? null)
  const name = (index: number) => `${props.label} ${index + 1}`
  const refuseAt = (index: number) =>
    props.refuse && props.refuse.index === index ? (
      <span className="imp-card-refuse" role="alert">
        {props.refuse.text}
      </span>
    ) : null
  if (!props.photos.length && !staged.length && !props.refuse) return null
  return (
    <div className="imp-photo-row" data-testid={props.testId}>
      <span className="imp-card-label">{props.label}</span>
      <div className="imp-photo-list">
        {props.photos.map((photo, index) => (
          <span key={photo.pid} className="imp-photo-cell" data-pid={photo.pid}>
            <ServerTile photo={photo} name={name(index)} lead={index === 0} onOpen={() => setShown(index)} onFail={props.onFail} />
            {props.onRemove ? (
              <Button
                label={CARD_TEXT.removePhoto}
                icon="delete"
                iconOnly
                kind="tertiary"
                size="sm"
                help={CARD_TEXT.adminBack}
                disabled={props.busy}
                name={`improve_photo_remove_${photo.pid}`}
                onClick={() => props.onRemove?.(photo.pid)}
              />
            ) : null}
            {refuseAt(index)}
          </span>
        ))}
        {staged.map((photo, index) => (
          <span key={photo.id} className="imp-photo-cell" data-staged="">
            <StagedTile photo={photo} name={name(props.photos.length + index)} lead={props.photos.length + index === 0} />
            {props.onDrop ? (
              <Button
                label={CARD_TEXT.dropStaged}
                icon="close"
                iconOnly
                kind="tertiary"
                size="sm"
                disabled={props.busy}
                name="improve_photo_drop"
                onClick={() => props.onDrop?.(photo.id)}
              />
            ) : null}
            {refuseAt(props.photos.length + index)}
          </span>
        ))}
      </div>
      {props.refuse && props.refuse.index === null ? (
        <span className="imp-card-refuse" role="alert">
          {props.refuse.text}
        </span>
      ) : null}
      <Dialog open={viewing !== null} title={shown === null ? '' : name(shown)} size="lg" kind="viewer" onClose={() => setShown(null)} name="improve_photo_view">
        {viewing ? <Big path={viewing.view} onFail={props.onFail} /> : null}
      </Dialog>
    </div>
  )
}

/** 뺀 사진 — 관리자에게만 실리는 줄(30일 안 · 정리 전). 미리보기와 「되살리기」. */
export function RemovedPhotos(props: { items: readonly ImproveRemovedPhoto[]; busy: boolean; onRestore: (pid: number) => void; onFail?: PhotoFail }) {
  if (!props.items.length) return null
  return (
    <div className="imp-photo-row" data-removed="" data-testid="improve-removed-photos">
      <span className="imp-card-label">{CARD_TEXT.removed}</span>
      <div className="imp-photo-list">
        {props.items.map((photo) => (
          <span key={photo.pid} className="imp-photo-cell" data-pid={photo.pid}>
            <RemovedTile photo={photo} onFail={props.onFail} />
            <Button
              label={CARD_TEXT.restorePhoto}
              kind="secondary"
              size="sm"
              disabled={props.busy}
              name={`improve_photo_restore_${photo.pid}`}
              onClick={() => props.onRestore(photo.pid)}
            />
          </span>
        ))}
      </div>
    </div>
  )
}

function RemovedTile(props: { photo: ImproveRemovedPhoto; onFail?: PhotoFail }) {
  const url = usePhoto(props.photo.thumb, props.onFail)
  return (
    <span className="imp-photo" data-side={props.photo.side}>
      <Picture url={url} alt={`${CARD_TEXT.removed} ${props.photo.side === 'before' ? CARD_TEXT.beforePhotos : CARD_TEXT.afterPhotos}`} />
    </span>
  )
}
