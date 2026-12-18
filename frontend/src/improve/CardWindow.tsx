// Purpose: 개선 카드 창 한 부품 — 보기(머리 · 자리 · 쓴 사람 · 전 · 후 사진 · 날짜 · 글) · 쓰기(넣기 · 고치기 칸과 칸 곁 거부 글) · 단추(서버 card.can 만 — 등급 밖은 숨김) · 사진 두 벌 준비와 올리기 · 영구 지우기 확인. 그릇(옆 판 · 팝업)은 부르는 쪽이 준다.
// 쓰기 답의 알림(notices)은 그대로 알림창에 싣고, 알림이 없는 4xx 는 서버 글로 경고 · 실패 한 줄을 낸다. 판이 달라 409 면 카드를 다시 읽는다(쓰던 칸은 둔다).
// 고치는 동안 카드가 바뀌면(사진 쓰기 답 · 409 다시 읽기) 손대지 않은 칸은 새 카드 값으로 옮기고, 저장은 손댄 칸만 싣는다.
// 분류 목록(숨기지 않은 분류)이 있으면 분류 칸에 「분류 없음」 이 없고 고른 값 없이 시작한다 — 고르지 않고 저장하면 보내지 않고 칸 곁 거부 글만 선다.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { AlertNote } from '../api/types.ts'
import { lostAnswer, newIdempotencyKey, ResendKey, type WriteAnswer } from '../api/write.ts'
import { alertsStore } from '../state/alerts.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { DataErrorMark } from '../ui/DataErrorMark.tsx'
import { SelectBox, TextArea, TextInput } from '../ui/controls.tsx'
import { Button } from '../ui/kit/Button.tsx'
import { ConfirmDialog } from '../ui/kit/ConfirmDialog.tsx'
import { LoadingLine } from '../ui/kit/StateLine.tsx'
import { DateRangeField } from '../ui/stlike/DateRangeField.tsx'
import {
  createCard,
  editCard,
  hideCard,
  purgeCard,
  readAround,
  readCard,
  readPurgePreview,
  removePhoto,
  restoreCard,
  restorePhoto,
  uploadPhoto,
} from './api.ts'
import {
  CARD_TEXT,
  catLabel,
  catOptions,
  catRequired,
  changedFields,
  checkDates,
  clashNote,
  editBody,
  emptyForm,
  fallbackNote,
  formOf,
  freshNote,
  partialNote,
  placeLine,
  rebaseForm,
  REFUSED_TEXTS,
  sameForm,
  STATE_WORDS,
  type CardForm,
} from './cardText.ts'
import type { MapLink } from './link.ts'
import { preparePhoto, photoLimitsOf, type PrepDeps, type PrepFailure } from './photoPrep.ts'
import { PhotoRow, RemovedPhotos, type StagedPhoto } from './photos.tsx'
import { dayBounds } from './query.ts'
import { MARK_TEXT } from './storeState.ts'
import type {
  ImproveBeside,
  ImproveCan,
  ImproveCard,
  ImproveCategory,
  ImproveLimits,
  ImprovePhotoNotices,
  ImprovePurgePreview,
  ImproveSide,
  ImproveWriteResult,
} from './types.ts'
import './catColors.css'
import './cardWindow.css'

export type CardWindowProps = {
  /** 새 카드 자리(넣기) — 주면 넣기 꼴, 아니면 no 의 카드(R1). */
  draft?: { floor: string; x: number; y: number; asof: string } | null
  no?: number | null
  /** 보기 전용(3D 카드 핀): 쓰기 칸 · 단추 없음, 「개선 지도에서 열기」 만. */
  readOnly?: boolean
  categories: ImproveCategory[]
  can: ImproveCan
  /** 사진 상한 · 알림 꼴 — null 이면 사진 더하기 단추를 잠근다(까닭 = can.why 또는 「층을 열어 올립니다」). */
  limits: ImproveLimits | null
  notices: ImprovePhotoNotices | null
  /** 서버 업무 오늘(meta.today) — 전 날짜 처음 값 · 앞날 거부. */
  today: string
  /** 알림 줄의 화면 칸. */
  page: { title: string; href: string }
  onClose: () => void
  /** 쓰기 뒤(만듦 · 고침 · 숨김 · 되살림 · 지움 · 사진) — 화면이 IMPROVE_KEY 를 무르고 draft · open 을 고친다. */
  onSaved: (result: { no: number; card: ImproveCard | null; ver: number | null; purged?: boolean }) => void
  /** 저장하지 않은 초안이 있는가(떠날 때 묻기 — 화면이 localEditsStore 에도 싣는다). */
  onDirty?: (dirty: boolean) => void
  /** 보기 전용에서 「개선 지도에서 열기」(UI-NAV-01). */
  onOpenMap?: (link: MapLink) => void
  /** 사진 굽기 길(시험 · 다른 실행 환경 — 기본은 브라우저 캔버스). */
  prep?: PrepDeps
  /** 머리 줄(제목 · 자리 · 닫기)을 세울 바깥 자리 — 옆 판 머리(접기 단추 앞 — UI-LAY-09). 주면 그리로(null 이면 자리가 설 때까지
   *  그리지 않음), 주지 않으면 창 안 맨 위다. */
  headSlot?: HTMLElement | null | undefined
}

type Busy = 'save' | 'photo' | 'hide' | 'restore' | 'purge' | 'remove' | 'restorePhoto' | null
type Staged = Record<ImproveSide, StagedPhoto[]>
type PhotoRefuse = { side: ImproveSide; index: number | null; text: string }

const SIDES: readonly ImproveSide[] = ['before', 'after']
const ACCEPT = 'image/jpeg,image/png,image/heic,image/heif,.jpg,.jpeg,.png,.heic,.heif'
let stagedSeq = 0

function sideLabel(side: ImproveSide): string {
  return side === 'before' ? CARD_TEXT.beforePhotos : CARD_TEXT.afterPhotos
}

function floorWord(floor: string): string {
  return floor.replace('-', ' ')
}

/** 칸 곁 거부 글 한 줄(입력 곁에 서는 것은 거부 글뿐 — UI-TXT-01). */
function Refuse(props: { text: string | null | undefined; field: string }) {
  if (!props.text) return null
  return (
    <span className="imp-card-refuse" role="alert" data-field={props.field}>
      {props.text}
    </span>
  )
}

function CatMark(props: { cat: number | null; categories: readonly ImproveCategory[] }) {
  const item = props.cat === null ? null : (props.categories.find((one) => one.id === props.cat) ?? null)
  return (
    <span className="imp-cat" data-cat={props.cat ?? 'none'}>
      <span className="imp-cat-dot" data-cat-color={item?.color} aria-hidden="true" />
      {item ? (
        <>
          <span className="imp-cat-letter">{item.letter}</span>
          <span>{item.name}</span>
        </>
      ) : (
        <span>{CARD_TEXT.noCat}</span>
      )}
    </span>
  )
}

function StateMark(props: { card: ImproveCard }) {
  if (props.card.hidden || props.card.state === null) {
    return (
      <span className="imp-state" data-state="hidden">
        {CARD_TEXT.hidden}
      </span>
    )
  }
  return (
    <span className="imp-state" data-state={props.card.state}>
      <span className="imp-state-shape" aria-hidden="true" />
      {STATE_WORDS[props.card.state]}
    </span>
  )
}

export function CardWindow(props: CardWindowProps) {
  const { draft, categories, can, limits, notices, today, page } = props
  const readOnly = props.readOnly ?? false
  const isNew = Boolean(draft)
  const no = props.no ?? null
  const closeRef = useRef(props.onClose)
  const dirtyRef = useRef(props.onDirty)
  useEffect(() => {
    closeRef.current = props.onClose
    dirtyRef.current = props.onDirty
  })

  const [card, setCard] = useState<ImproveCard | null>(null)
  const [failed, setFailed] = useState(false)
  const [editing, setEditing] = useState(isNew)
  const [form, setFormState] = useState<CardForm>(() => emptyForm(today))
  const [base, setBase] = useState<CardForm>(() => emptyForm(today))
  const [staged, setStaged] = useState<Staged>({ before: [], after: [] })
  const [beside, setBeside] = useState<ImproveBeside | null>(null)
  const [photoRefuse, setPhotoRefuse] = useState<PhotoRefuse | null>(null)
  const [busy, setBusy] = useState<Busy>(null)
  const [place, setPlace] = useState<{ text: string; offPlan: boolean } | null>(null)
  const [purgeAsk, setPurgeAsk] = useState<ImprovePurgePreview | null>(null)
  const [closeAsk, setCloseAsk] = useState(false)
  const keys = useRef(new Map<string, ResendKey>())
  const pickers = useRef<Record<ImproveSide, HTMLInputElement | null>>({ before: null, after: null })
  // 비동기 쓰기 답이 올 때의 폼 · 기준 — 누른 때의 값이 아니라 그 사이 사용자가 더 고친 값을 본다.
  const latest = useRef({ form, base, editing })
  useEffect(() => {
    latest.current = { form, base, editing }
  })

  const keyOf = (act: string): ResendKey => {
    const held = keys.current.get(act)
    if (held) return held
    const made = new ResendKey()
    keys.current.set(act, made)
    return made
  }
  const notify = (notes: readonly AlertNote[] | null | undefined) => {
    if (notes?.length) alertsStore.getState().ingest(notes, page)
  }
  const lost = () => notify([fallbackNote(0, null, SHELL_TEXT.failed)])
  // 사진 받기 실패 — 칸은 빈 채 두고 같은 화면에서 한 번 알린다(카드 목록 미리보기 알림과 같은 코드).
  const photoFailed = () =>
    notify([{ id: `${page.href}-photo`, code: 'IM-09', kind: 'event', level: 'check', short: CARD_TEXT.photoFailed, full: CARD_TEXT.photoFailed }])

  /** 새 카드를 받는다 — 고치는 중이면 폼을 새 카드에 맞추고(손대지 않은 칸 옮김), 판이 달라 다시 읽은 것이면 겹친 칸을 알린다. */
  const takeCard = (next: ImproveCard, conflict = false) => {
    setCard(next)
    const held = latest.current
    if (isNew || !held.editing) return
    const moved = rebaseForm(held.form, held.base, next)
    latest.current = { ...held, form: moved.form, base: moved.base }
    setFormState(moved.form)
    setBase(moved.base)
    if (conflict && moved.clashed.length) alertsStore.getState().ingest([clashNote(moved.clashed)], page)
  }
  const takeRef = useRef(takeCard)
  useEffect(() => {
    takeRef.current = takeCard
  })

  // 카드 받기(R1) — 숨긴 카드 · 도면 밖 카드도 번호로 선다. 없으면(404) 알림을 내고 창을 닫는다. 판이 달라(409) 다시 읽을 때도 이 길이다.
  const fetchCard = useCallback(
    (target: number, alive: () => boolean, conflict = false) => {
      readCard(target).then(
        (answer) => {
          if (!alive()) return
          if (answer.ok) {
            takeRef.current(answer.data.card, conflict)
            setFailed(false)
            return
          }
          const notes = (answer.data as ImproveWriteResult | null)?.notices
          alertsStore.getState().ingest(notes?.length ? notes : [fallbackNote(answer.status, answer.code, answer.message)], page)
          if (answer.status === 404) closeRef.current()
          else setFailed(true)
        },
        () => {
          if (!alive()) return
          alertsStore.getState().ingest([fallbackNote(0, null, SHELL_TEXT.failed)], page)
          setFailed(true)
        },
      )
    },
    [page],
  )
  useEffect(() => {
    if (isNew || no === null) return
    let alive = true
    fetchCard(no, () => alive)
    return () => {
      alive = false
    }
  }, [isNew, no, fetchCard])

  // 넣기 자리의 그때 이름(R14) — 저장 때 서버가 다시 짓는다. 도면 밖이면 저장을 미리 잠근다.
  const draftFloor = draft?.floor ?? null
  const draftX = draft?.x ?? null
  const draftY = draft?.y ?? null
  const draftAsof = draft?.asof ?? null
  useEffect(() => {
    if (draftFloor === null || draftX === null || draftY === null || draftAsof === null) return
    let alive = true
    readAround(draftFloor, draftX, draftY, draftAsof).then(
      (answer) => {
        if (alive && answer.ok) setPlace({ text: answer.data.place, offPlan: answer.data.off_plan !== null })
      },
      () => undefined,
    )
    return () => {
      alive = false
    }
  }, [draftFloor, draftX, draftY, draftAsof])

  const stagedCount = staged.before.length + staged.after.length
  const dirty = editing && !readOnly && (!sameForm(form, base) || stagedCount > 0)
  useEffect(() => {
    dirtyRef.current?.(dirty)
  }, [dirty])
  useEffect(() => () => dirtyRef.current?.(false), [])

  const setForm = (next: CardForm) => {
    setFormState(next)
    setBeside(null)
  }
  const refused = (answer: WriteAnswer<ImproveWriteResult>) => {
    const notes = answer.data?.notices
    notify(notes?.length ? notes : [fallbackNote(answer.status, answer.code, answer.message)])
    const got = answer.data?.beside ?? null
    if (got?.field === 'photo') return got
    if (got) setBeside(got)
    if (answer.status === 409 && answer.code === 'conflict' && no !== null) fetchCard(no, () => true, true)
    if (answer.status === 404 && answer.code === 'gone') closeRef.current()
    return got
  }
  const saved = (result: { no: number; card: ImproveCard | null; ver: number | null | undefined; purged?: boolean }) => {
    props.onSaved({ no: result.no, card: result.card, ver: result.ver ?? null, ...(result.purged ? { purged: true } : {}) })
  }

  const hasAfterPhoto = isNew ? staged.after.length > 0 : (card?.photos.after.length ?? 0) > 0
  const dateProblem = editing ? checkDates(form.before, form.after, today, hasAfterPhoto) : null
  const besideText = (field: string): string | null => {
    if (beside && beside.field === field) return beside.text
    if (dateProblem && dateProblem.field === field) return dateProblem.text
    return null
  }
  const writeWhy = can.write ? null : (can.why ?? MARK_TEXT)
  const mustCat = catRequired(categories)
  const photoWhy = (side: ImproveSide): string | null => {
    if (!limits || !notices) return can.why ?? CARD_TEXT.photoLocked
    if (isNew && writeWhy) return writeWhy
    const have = isNew ? staged[side].length : (card?.photos[side].length ?? 0)
    return have >= limits.photos_per_side ? REFUSED_TEXTS.photos_full : null
  }
  const saveWhy: string | null =
    (isNew ? writeWhy : null) ??
    (form.title.trim() ? null : CARD_TEXT.titleBlank) ??
    (isNew && place?.offPlan ? REFUSED_TEXTS.off_plan : null) ??
    dateProblem?.text ??
    null

  // 사진 고르기 — 두 벌로 굽는다(거절은 알림 · 여럿 가운데 일부 실패는 장 수 한 줄). 넣기 꼴은 저장 뒤에 올리고, 고치기 꼴은 곧 올린다.
  const addPhotos = async (side: ImproveSide, files: File[]) => {
    if (!limits || !notices || !files.length) return
    const have = isNew ? staged[side].length : (card?.photos[side].length ?? 0)
    const taken = files.slice(0, Math.max(0, limits.photos_per_side - have))
    let failures = files.length - taken.length
    let why: PrepFailure | null = null
    let serverNotes: readonly AlertNote[] = []
    let doneNote: AlertNote | null = null
    let latestCard: ImproveCard | null = null
    let ver: number | null | undefined = null
    const made: StagedPhoto[] = []
    setBusy('photo')
    setPhotoRefuse(null)
    try {
      for (const file of taken) {
        const prepared = await preparePhoto(file, photoLimitsOf(limits), props.prep)
        if (!prepared.ok) {
          failures += 1
          why = prepared.why
          continue
        }
        if (isNew || !card) {
          stagedSeq += 1
          made.push({ id: `s${stagedSeq}`, view: prepared.view, thumb: prepared.thumb })
          continue
        }
        const answer = await uploadPhoto(card.no, side, prepared.view, prepared.thumb, newIdempotencyKey())
        if (answer.ok) {
          latestCard = answer.data.card ?? latestCard
          ver = answer.data.ver
          doneNote = answer.data.notices?.[0] ?? doneNote
          continue
        }
        failures += 1
        serverNotes = answer.data?.notices?.length ? answer.data.notices : [fallbackNote(answer.status, answer.code, answer.message)]
        const got = answer.data?.beside
        if (got?.field === 'photo') setPhotoRefuse({ side, index: got.index, text: got.text })
        if (answer.status === 409 || answer.status === 404) break
      }
    } catch {
      failures += 1
      serverNotes = [fallbackNote(0, null, SHELL_TEXT.failed)]
    } finally {
      setBusy(null)
    }
    if (made.length) setStaged((held) => ({ ...held, [side]: [...held[side], ...made] }))
    if (latestCard) takeCard(latestCard)
    if (failures && files.length > 1) notify([partialNote(notices.partial, failures)])
    else if (failures && why) notify([freshNote(notices[why])])
    else if (failures) notify(serverNotes.length ? serverNotes : [fallbackNote(409, null, REFUSED_TEXTS.photos_full)])
    else if (doneNote) notify([doneNote])
    if (latestCard) saved({ no: latestCard.no, card: latestCard, ver })
  }

  /** 분류를 골라야 하는데 비었으면 보내지 않고 칸 곁 거부 글만 세운다(서버 cat_unknown 과 같은 글 — 오류 알림 없음). */
  const catMissing = (cat: number | null | undefined): boolean => {
    if (!mustCat || cat !== null) return false
    setBeside({ kind: 'error', text: REFUSED_TEXTS.cat_unknown, field: 'cat', index: null })
    return true
  }

  const saveNew = async () => {
    if (!draft) return
    if (catMissing(form.cat)) return
    const body = { floor: draft.floor, x: draft.x, y: draft.y, asof: draft.asof, title: form.title.trim(), text: form.text, cat: form.cat, before: form.before ?? '' }
    const holder = keyOf('create')
    const key = holder.take(JSON.stringify(body))
    setBusy('save')
    setBeside(null)
    let answer: WriteAnswer<ImproveWriteResult>
    try {
      answer = await createCard(body, key)
      holder.settle(false)
    } catch (error) {
      holder.settle(lostAnswer(error))
      lost()
      setBusy(null)
      return
    }
    if (!answer.ok) {
      refused(answer)
      setBusy(null)
      return
    }
    notify(answer.data.notices)
    let made: ImproveCard | null = answer.data.card ?? null
    let ver = answer.data.ver
    const madeNo = made?.no ?? answer.data.no ?? null
    if (madeNo === null) {
      setBusy(null)
      return
    }
    // 만든 뒤의 일(사진 올리기 · 후 날짜)은 실패해도 만든 카드로 넘어간다 — 넣기 꼴이 남아 다시 누르면 카드가 둘 생기지 않게.
    let failures = 0
    for (const side of SIDES) {
      for (const photo of staged[side]) {
        try {
          const up = await uploadPhoto(madeNo, side, photo.view, photo.thumb, newIdempotencyKey())
          if (up.ok) {
            made = up.data.card ?? made
            ver = up.data.ver ?? ver
          } else failures += 1
        } catch {
          failures += 1
        }
      }
    }
    if (failures && notices) notify([partialNote(notices.partial, failures)])
    // 후 날짜는 후 사진이 붙은 뒤의 판(마지막 R8 답의 rev)에 싣는다 — 서버가 첫 후 사진에 채운 날과 같으면 보내지 않는다.
    if (form.after && made && made.photos.after.length && made.after !== form.after) {
      try {
        const up = await editCard(madeNo, { rev: made.rev, after: form.after }, newIdempotencyKey())
        if (up.ok) {
          made = up.data.card ?? made
          ver = up.data.ver ?? ver
        } else notify(up.data?.notices?.length ? up.data.notices : [fallbackNote(up.status, up.code, up.message)])
      } catch {
        lost()
      }
    }
    setStaged({ before: [], after: [] })
    setBase(form)
    setBusy(null)
    saved({ no: madeNo, card: made, ver })
  }

  const saveEdit = async () => {
    if (!card) return
    const body = editBody(card, form, base)
    if (!changedFields(body)) {
      setEditing(false)
      return
    }
    if ('cat' in body && catMissing(body.cat)) return
    const holder = keyOf('edit')
    const key = holder.take(JSON.stringify([card.no, body]))
    setBusy('save')
    setBeside(null)
    try {
      const answer = await editCard(card.no, body, key)
      holder.settle(false)
      if (!answer.ok) {
        refused(answer)
        return
      }
      notify(answer.data.notices)
      const next = answer.data.card ?? null
      if (next) setCard(next)
      setEditing(false)
      saved({ no: card.no, card: next, ver: answer.data.ver })
    } catch (error) {
      holder.settle(lostAnswer(error))
      lost()
    } finally {
      setBusy(null)
    }
  }

  /** 한 번 누름 쓰기(숨기기 · 되살리기 · 사진 빼기 · 사진 되살리기). */
  const act = async (name: Exclude<Busy, null>, content: string, send: (key: string) => Promise<WriteAnswer<ImproveWriteResult>>) => {
    if (!card) return
    const holder = keyOf(name)
    const key = holder.take(content)
    setBusy(name)
    try {
      const answer = await send(key)
      holder.settle(false)
      if (!answer.ok) {
        refused(answer)
        return
      }
      notify(answer.data.notices)
      const next = answer.data.card ?? null
      if (next) takeCard(next)
      saved({ no: card.no, card: next, ver: answer.data.ver })
    } catch (error) {
      holder.settle(lostAnswer(error))
      lost()
    } finally {
      setBusy(null)
    }
  }

  const askPurge = async () => {
    if (!card) return
    setBusy('purge')
    try {
      const answer = await readPurgePreview(card.no)
      if (answer.ok) setPurgeAsk(answer.data)
      else refused(answer as WriteAnswer<ImproveWriteResult>)
    } catch {
      lost()
    } finally {
      setBusy(null)
    }
  }
  const doPurge = async () => {
    const preview = purgeAsk
    if (!card || !preview) return
    const holder = keyOf('purge')
    const key = holder.take(`${card.no}|${preview.rev}`)
    setBusy('purge')
    try {
      const answer = await purgeCard(card.no, preview.rev, key)
      holder.settle(false)
      setPurgeAsk(null)
      if (!answer.ok) {
        refused(answer)
        return
      }
      notify(answer.data.notices)
      saved({ no: card.no, card: null, ver: answer.data.ver, purged: true })
    } catch (error) {
      holder.settle(lostAnswer(error))
      lost()
    } finally {
      setBusy(null)
    }
  }

  const options = useMemo(() => catOptions(categories, form.cat), [categories, form.cat])
  const requestClose = () => {
    if (dirty) setCloseAsk(true)
    else props.onClose()
  }

  const close = (
    <Button label={CARD_TEXT.close} icon="close" iconOnly kind="tertiary" size="sm" name="improve_card_close" onClick={requestClose} />
  )
  const headRow = (children: ReactNode) => {
    const row = (
      <div className="imp-card-head" data-testid="improve-card-head">
        {children}
        {close}
      </div>
    )
    if (props.headSlot === undefined) return row
    return props.headSlot ? createPortal(row, props.headSlot) : null
  }
  const confirms = (
    <>
      <ConfirmDialog
        open={closeAsk}
        title={CARD_TEXT.leaveTitle}
        confirmLabel={CARD_TEXT.leaveClose}
        danger
        onConfirm={() => {
          setCloseAsk(false)
          dirtyRef.current?.(false)
          props.onClose()
        }}
        onClose={() => setCloseAsk(false)}
        name="improve_card_leave"
      >
        <p>{CARD_TEXT.leaveLost}</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={purgeAsk !== null}
        title={CARD_TEXT.purge}
        confirmLabel={CARD_TEXT.purge}
        danger
        busy={busy === 'purge'}
        onConfirm={() => void doPurge()}
        onClose={() => setPurgeAsk(null)}
        name="improve_card_purge"
      >
        <p className="imp-card-value" data-testid="improve-purge-line">
          {purgeAsk?.line}
        </p>
      </ConfirmDialog>
    </>
  )

  if (!isNew && !card) {
    return (
      <section className="imp-card" data-testid="improve-card-window" aria-label={CARD_TEXT.window}>
        {headRow(<span className="imp-card-grow" />)}
        {failed ? <DataErrorMark code="FL-04" text={MARK_TEXT} next={null} /> : <LoadingLine label={CARD_TEXT.window} />}
      </section>
    )
  }

  const photoPicker = (side: ImproveSide) => {
    const why = photoWhy(side)
    return (
      <span className="imp-card-add">
        <input
          ref={(node) => {
            pickers.current[side] = node
          }}
          type="file"
          accept={ACCEPT}
          multiple
          className="capa-sr-only"
          tabIndex={-1}
          aria-hidden="true"
          data-testid={`improve-photo-input-${side}`}
          onChange={(event) => {
            const files = [...(event.target.files ?? [])]
            event.target.value = ''
            void addPhotos(side, files)
          }}
        />
        <Button
          label={side === 'before' ? CARD_TEXT.addBefore : CARD_TEXT.addAfter}
          kind="secondary"
          size="sm"
          disabled={Boolean(why) || busy !== null}
          why={why}
          name={`improve_photo_add_${side}`}
          onClick={() => pickers.current[side]?.click()}
        />
      </span>
    )
  }

  const photoRows = (removable: boolean) =>
    SIDES.map((side) => (
      <PhotoRow
        key={side}
        label={sideLabel(side)}
        photos={card?.photos[side] ?? []}
        staged={isNew ? staged[side] : undefined}
        onRemove={
          removable && card?.can.photo
            ? (pid) => void act('remove', `${card.no}|${pid}`, (key) => removePhoto(card.no, pid, key))
            : undefined
        }
        onDrop={isNew ? (id) => setStaged((held) => ({ ...held, [side]: held[side].filter((photo) => photo.id !== id) })) : undefined}
        busy={busy !== null}
        refuse={photoRefuse?.side === side ? photoRefuse : null}
        testId={`improve-photos-${side}`}
        onFail={photoFailed}
      />
    ))

  if (editing && !readOnly) {
    const selected = options.find((item) => item.id === form.cat)
    const bounds = dayBounds(today)
    return (
      <section className="imp-card" data-testid="improve-card-window" data-mode={isNew ? 'new' : 'edit'} aria-label={CARD_TEXT.window}>
        {headRow(
          <span className="imp-card-grow imp-card-place" data-testid="improve-card-place">
            {draft ? placeLine(floorWord(draft.floor), place?.text) : card ? placeLine(card.floor_label, card.place) : ''}
          </span>,
        )}
        <div className="imp-card-form st-widgets">
          <TextInput
            label={CARD_TEXT.title}
            value={form.title}
            maxLength={limits?.title}
            dataKey="improve_card_title"
            onChange={(value) => setForm({ ...form, title: value })}
          />
          <Refuse text={besideText('title')} field="title" />
          <TextArea
            label={CARD_TEXT.text}
            value={form.text}
            maxLength={limits?.text}
            height={140}
            dataKey="improve_card_text"
            onChange={(value) => setForm({ ...form, text: value })}
          />
          <Refuse text={besideText('text')} field="text" />
          <SelectBox
            label={CARD_TEXT.cat}
            options={mustCat ? options.map(catLabel) : [CARD_TEXT.noCat, ...options.map(catLabel)]}
            value={selected ? catLabel(selected) : mustCat ? '' : CARD_TEXT.noCat}
            dataKey="improve_card_cat"
            onChange={(value) => setForm({ ...form, cat: options.find((item) => catLabel(item) === value)?.id ?? null })}
          />
          <Refuse text={besideText('cat')} field="cat" />
          <div className="imp-card-dates">
            <div>
              <DateRangeField
                label={CARD_TEXT.before}
                mode="single"
                start={form.before}
                end={form.before}
                min={bounds.min}
                max={bounds.max}
                today={today}
                name="improve_card_before"
                testId="improve-card-before"
                onApply={(range) => setForm({ ...form, before: range.start })}
              />
              <Refuse text={besideText('before')} field="before" />
            </div>
            <div>
              <DateRangeField
                label={CARD_TEXT.after}
                mode="single"
                start={form.after}
                end={form.after}
                min={form.before && form.before > bounds.min ? form.before : bounds.min}
                max={bounds.max}
                today={today}
                clearable
                disabled={!hasAfterPhoto}
                name="improve_card_after"
                testId="improve-card-after"
                onApply={(range) => setForm({ ...form, after: range.start })}
              />
              <Refuse text={besideText('after')} field="after" />
            </div>
          </div>
          <Refuse text={besideText('floor')} field="floor" />
          {photoRows(!isNew)}
          <div className="imp-card-adds">
            {photoPicker('before')}
            {photoPicker('after')}
          </div>
        </div>
        <div className="imp-card-actions">
          <Button
            label={CARD_TEXT.save}
            kind="primary"
            busy={busy === 'save'}
            disabled={Boolean(saveWhy) || (busy !== null && busy !== 'save')}
            why={saveWhy}
            name="improve_card_save"
            onClick={() => void (isNew ? saveNew() : saveEdit())}
          />
          <Button
            label={CARD_TEXT.cancel}
            kind="secondary"
            disabled={busy === 'save'}
            name="improve_card_cancel"
            onClick={() => {
              if (isNew) {
                props.onClose()
                return
              }
              setFormState(base)
              setBeside(null)
              setEditing(false)
            }}
          />
        </div>
        {confirms}
      </section>
    )
  }

  if (!card) return null
  const cardCan = card.can
  return (
    <section className="imp-card" data-testid="improve-card-window" data-mode="view" data-no={card.no} aria-label={CARD_TEXT.window}>
      {headRow(<h2 className="imp-card-grow imp-card-title">{card.title}</h2>)}
      <div className="imp-card-marks">
        <StateMark card={card} />
        <CatMark cat={card.cat} categories={categories} />
      </div>
      <dl className="imp-card-facts">
        <dt>{CARD_TEXT.place}</dt>
        <dd className="imp-card-value">{placeLine(card.floor_label, card.place)}</dd>
        <dt>{CARD_TEXT.author}</dt>
        <dd className="imp-card-value">{card.author}</dd>
        <dt>{CARD_TEXT.before}</dt>
        <dd className="imp-card-value">{card.before}</dd>
        {card.after ? (
          <>
            <dt>{CARD_TEXT.after}</dt>
            <dd className="imp-card-value">{card.after}</dd>
          </>
        ) : null}
      </dl>
      {photoRows(false)}
      {card.text ? <p className="imp-card-text">{card.text}</p> : null}
      {!readOnly && cardCan.restore_photo ? (
        <RemovedPhotos
          items={card.removed}
          busy={busy !== null}
          onRestore={(pid) => void act('restorePhoto', `${card.no}|${pid}`, (key) => restorePhoto(card.no, pid, key))}
          onFail={photoFailed}
        />
      ) : null}
      <div className="imp-card-actions">
        {readOnly ? (
          props.onOpenMap ? (
            <Button
              label={CARD_TEXT.openMap}
              kind="secondary"
              icon="map"
              name="improve_card_open_map"
              onClick={() => props.onOpenMap?.({ floor: card.floor, card: card.no, range: null, cats: [] })}
            />
          ) : null
        ) : (
          <>
            {cardCan.edit ? (
              <Button
                label={CARD_TEXT.edit}
                kind="secondary"
                disabled={busy !== null}
                name="improve_card_edit"
                onClick={() => {
                  const next = formOf(card)
                  setFormState(next)
                  setBase(next)
                  setBeside(null)
                  setEditing(true)
                }}
              />
            ) : null}
            {cardCan.hide ? (
              <Button
                label={CARD_TEXT.hide}
                kind="secondary"
                help={CARD_TEXT.adminBack}
                busy={busy === 'hide'}
                disabled={busy !== null && busy !== 'hide'}
                name="improve_card_hide"
                onClick={() => void act('hide', `${card.no}|${card.rev}`, (key) => hideCard(card.no, key))}
              />
            ) : null}
            {cardCan.restore ? (
              <Button
                label={CARD_TEXT.restore}
                kind="secondary"
                busy={busy === 'restore'}
                disabled={busy !== null && busy !== 'restore'}
                name="improve_card_restore"
                onClick={() => void act('restore', `${card.no}|${card.rev}`, (key) => restoreCard(card.no, key))}
              />
            ) : null}
            {cardCan.purge ? (
              <Button
                label={CARD_TEXT.purge}
                kind="danger"
                busy={busy === 'purge'}
                disabled={busy !== null && busy !== 'purge'}
                name="improve_card_purge"
                onClick={() => void askPurge()}
              />
            ) : null}
          </>
        )}
      </div>
      {confirms}
    </section>
  )
}
