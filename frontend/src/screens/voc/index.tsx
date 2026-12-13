// Purpose: VOC — 지금 앱 app_pages/voc.py 와 같은 글 · 동작, 자리는 작업 면 우선(D3-Q5 줄 4).
// 맨 위 머리 줄(수 한 줄 · 오른쪽 끝 「새 글 쓰기」 단추 — 메모 「우상단 헤더」) → 「적어 둔 답변」 칸 → 글마다
// 펼침 상자(배지 · 본문 · 답글 · 답변 폼 · 곁 거절 칸 · 개발자만 답변 완료 · 삭제 확인). 「새 글 쓰기」 는 팝업(작성자 · 분류 · 제목 ·
// 내용 · 글 올리기 · 초안 보관 · 곁 거절 칸 — 올리면 닫힘, 거절은 팝업 안 곁 한 줄), 사이드바에는 「VOC 필터」 카드. 글 · 수 · 거르기는 서버가
// 짓고(결정 4), 쓰기는 지금 저장소 함수를 부르는 새 서버 창구로 보낸다(결정 1). 검색어 · 거르기 · 펼침 · 적던
// 글은 화면 값 칸에 두어 탭을 다녀와도 남는다.
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import type { WriteAnswer } from '../../api/write.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import {
  Alert,
  Badge,
  Button,
  Checkbox,
  Divider,
  Expander,
  MultiSelect,
  SearchInput,
  SelectBox,
  TextArea,
  TextInput,
  Toggle,
} from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Dialog } from '../../ui/stlike/stlike.tsx'
import {
  deleteVoc,
  postVoc,
  replyVoc,
  resolveVoc,
  useVocView,
  writeKey,
  type VocFilter,
  type VocPost,
  type VocView,
  type WriteResult,
} from './api.ts'
import { keptStore, useKept } from './kept.ts'
import './voc.css'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { staleMark } from '../../ui/stale.ts'

const SCREEN = 'voc'
const PAGE = { title: 'VOC', href: 'voc' }
type Beside = { kind: 'error' | 'warning'; text: string } | null

function notify(notes: readonly AlertNote[] | undefined): void {
  if (notes?.length) alertsStore.getState().ingest(notes, PAGE)
}

/** 쓰기 하나를 겹치지 않게 — 같은 이름의 누름이 아직 도는 동안 온 누름은 버린다(서버 열쇠 거름 앞의 첫 그물). */
function useOnce() {
  const running = useRef(new Set<string>())
  return useCallback(async <T,>(name: string, work: () => Promise<T>): Promise<T | null> => {
    if (running.current.has(name)) return null
    running.current.add(name)
    try {
      return await work()
    } finally {
      running.current.delete(name)
    }
  }, [])
}

function serverFailure(error: unknown): string {
  return (error instanceof ApiError ? error.detail : null) ?? SHELL_TEXT.failed
}

function KeptReplies(props: { texts: Record<string, string> }) {
  const kept = useKept()
  if (!kept.length) return null
  return (
    <div className="capa-voc-kept" data-key="voc_kept_replies">
      <p className="st-caption">{props.texts.kept_caption}</p>
      <pre className="st-code">{kept.join('\n\n')}</pre>
      <Button
        label={props.texts.kept_close ?? ''}
        icon="close"
        kind="tertiary"
        help={props.texts.kept_close_help}
        dataKey="voc_kept_reply_close"
        onClick={() => keptStore.getState().clear()}
      />
    </div>
  )
}

/** 「새 글 쓰기」 — 화면 머리 줄 오른쪽 끝 단추와 그 팝업(D3-Q5 줄 4 move · 메모 「VOC도 우상단 헤더에 버튼 배치해줘」). 적던 글 ·
 *  초안 보관 · 되살림(VO-02)은 이 부품이 늘 붙어 있어 지금처럼 화면을 열 때 돈다 — 팝업은 칸만 보인다. */
function NewPost(props: {
  view: VocView
  author: string
  setAuthor: (value: string) => void
  once: ReturnType<typeof useOnce>
}) {
  const { view, author, setAuthor, once } = props
  const [open, setOpen] = useState(false)
  const texts = view.texts
  const queryClient = useQueryClient()
  const [category, setCategory] = useScreenValue(SCREEN, 'post.category', view.categories[0] ?? '')
  const [title, setTitle] = useScreenValue(SCREEN, 'post.title', '')
  const [body, setBody] = useScreenValue(SCREEN, 'post.body', '')
  const [generation, setGeneration] = useScreenValue(SCREEN, 'post.generation', 0)
  const [beside, setBeside] = useScreenValue<Beside>(SCREEN, 'post.beside', null)
  const [busy, setBusy] = useState(false)
  const storageKey = view.draft.storage_key
  const restored = useRef(false)
  const lastPosted = useRef(0)

  // 초안 보관 — 쓰는 동안 이 브라우저 탭에 적고, 빈 폼으로 다시 열리면(새로고침) 되살려 VO-02 를 알린다.
  useEffect(() => {
    if (restored.current) return
    restored.current = true
    if (title || body) return
    try {
      const stored = JSON.parse(window.sessionStorage.getItem(storageKey) ?? 'null') as { title?: unknown; body?: unknown } | null
      const keptTitle = typeof stored?.title === 'string' ? stored.title : ''
      const keptBody = typeof stored?.body === 'string' ? stored.body : ''
      if (!keptTitle && !keptBody) return
      setTitle(keptTitle)
      setBody(keptBody)
      notify([view.draft.restored])
    } catch {
      // 탭 칸을 못 읽으면 되살리지 않는다.
    }
  }, [storageKey, title, body, setTitle, setBody, view.draft.restored])

  useEffect(() => {
    if (!restored.current) return
    try {
      if (title || body) window.sessionStorage.setItem(storageKey, JSON.stringify({ title, body }))
      else window.sessionStorage.removeItem(storageKey)
    } catch {
      // 탭 칸을 못 쓰면 보관하지 않는다.
    }
  }, [storageKey, title, body])

  const submit = () =>
    once('post', async () => {
      // 느린 두 번 누름의 꼬리 — 방금 비운 폼의 빈 제출은 거절하지 않고 버린다(성공 알림이 그대로 남는다 —
      // 지금 write_guard.just_written 창).
      if (!title.trim() && !body.trim() && Date.now() - lastPosted.current < view.trailing_press_ms) return
      const payload = { category, title, body, author }
      setBusy(true)
      try {
        const answer = await postVoc(payload, writeKey('post', generation, payload))
        notify(answer.data.notices)
        if (answer.ok) {
          lastPosted.current = Date.now()
          setTitle('')
          setBody('')
          setBeside(null)
          setGeneration(generation + 1)
          setOpen(false)
          try {
            window.sessionStorage.removeItem(storageKey)
          } catch {
            // 무시
          }
        } else {
          // 거절된 제출은 적은 제목 · 내용을 지우지 않는다(2026-10-05 E2E).
          setBeside(answer.data.beside ?? null)
        }
        // 다시 받기는 기다리지 않는다 — 기다리면 거절 뒤 곧바로 고쳐 다시 누른 누름이 「진행 중」 으로 버려진다(같은 요청
        // 거름은 쓰기 열쇠가 맡는다).
        void queryClient.invalidateQueries({ queryKey: ['voc'] })
      } catch (error) {
        setBeside({ kind: 'error', text: serverFailure(error) })
      } finally {
        setBusy(false)
      }
    })

  return (
    <>
      <Button label={texts.new_post ?? ''} icon="edit_note" kind="primary" dataKey="voc_new_post_open" onClick={() => setOpen(true)} />
      <Dialog title={texts.new_post ?? ''} icon="edit_note" width="medium" open={open} onClose={() => setOpen(false)} name="voc_new_post">
      <TextInput
        label={texts.author ?? ''}
        value={author}
        onChange={setAuthor}
        placeholder={texts.author_placeholder}
        maxLength={view.limits.author}
        help={texts.author_help}
        dataKey="voc_author"
      />
      <form
        className="capa-voc-form"
        data-key="voc_post_form"
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <div className="capa-voc-form-row">
          <SelectBox label={texts.category ?? ''} options={view.categories} value={category} onChange={setCategory} dataKey="voc_post_category" />
          <TextInput
            label={texts.post_title ?? ''}
            value={title}
            onChange={setTitle}
            placeholder={texts.post_title_placeholder}
            maxLength={view.limits.title}
            dataKey="voc_post_title"
          />
        </div>
        <TextArea
          label={texts.post_body ?? ''}
          value={body}
          onChange={setBody}
          placeholder={texts.post_body_placeholder}
          maxLength={view.limits.body}
          height={view.heights.body}
          dataKey="voc_post_body"
        />
        <Button type="submit" label={texts.submit_post ?? ''} icon="send" kind="primary" width="stretch" busy={busy} dataKey="voc_post_submit" />
      </form>
      <div className="capa-voc-beside" data-key="voc_post_form_error">
        {beside ? <Alert kind={beside.kind}>{beside.text}</Alert> : null}
      </div>
      </Dialog>
    </>
  )
}

function PostBox(props: {
  post: VocPost
  view: VocView
  author: string
  filter: VocFilter
  once: ReturnType<typeof useOnce>
  /** 다시 읽는 동안 글 펼침 머리 천천히 흐림(staleMark). */
  stale?: 'true' | undefined
}) {
  const { post, view, author, filter, once } = props
  const texts = view.texts
  const queryClient = useQueryClient()
  const [open, setOpen] = useScreenValue(SCREEN, `open.${post.id}`, false)
  const [reply, setReply] = useScreenValue(SCREEN, `reply.${post.id}`, '')
  const [replyGeneration, setReplyGeneration] = useScreenValue(SCREEN, `reply.generation.${post.id}`, 0)
  const [resolveGeneration, setResolveGeneration] = useScreenValue(SCREEN, `resolve.generation.${post.id}`, 0)
  const [confirm, setConfirm] = useScreenValue(SCREEN, `delete.${post.id}`, false)
  const [beside, setBeside] = useScreenValue<Beside>(SCREEN, `beside.${post.id}`, null)
  const [busy, setBusy] = useState<string | null>(null)
  const lastResolved = useRef(0)
  const lastReplied = useRef(0)

  const after = async (answer: WriteAnswer<WriteResult>, onOk: () => void) => {
    notify(answer.data.notices)
    if (answer.ok) {
      setBeside(null)
      onOk()
    } else {
      setBeside(answer.data.beside ?? null)
      if (answer.data.kept) keptStore.getState().keep(answer.data.kept)
    }
    await queryClient.invalidateQueries({ queryKey: ['voc'] })
  }

  const run = (name: string, work: () => Promise<void>) =>
    once(`${name}.${post.id}`, async () => {
      setBusy(name)
      try {
        await work()
      } catch (error) {
        setBeside({ kind: 'error', text: serverFailure(error) })
      } finally {
        setBusy(null)
      }
    })

  const submitReply = () =>
    run('reply', async () => {
      // 느린 두 번 누름의 꼬리 — 방금 비운 답변 칸의 빈 제출은 버린다(「답변 내용을 입력하세요.」 를 남기지 않는다).
      if (!reply.trim() && Date.now() - lastReplied.current < view.trailing_press_ms) return
      const payload = {
        body: reply,
        author,
        filter: { category: filter.category, open_only: filter.openOnly, q: filter.q },
      }
      const answer = await replyVoc(post.id, payload, writeKey(`reply-${post.id}`, replyGeneration, { body: reply, author }))
      await after(answer, () => {
        lastReplied.current = Date.now()
        setReply('')
        setReplyGeneration(replyGeneration + 1)
      })
      // 지운 글 · 상자가 서지 않는 거절은 적은 답변을 맨 위 칸으로 옮겼다 — 칸은 비운다.
      if (!answer.ok && answer.data.kept) setReply('')
    })

  const toggleResolved = () => {
    // 답변 완료 표시 직후 같은 자리에 선 반대 단추에 닿은 누름은 더블클릭의 둘째다 — 되돌리지 않는다.
    if (Date.now() - lastResolved.current < view.trailing_press_ms) return
    return run('resolve', async () => {
      const target = !post.resolved
      const answer = await resolveVoc(post.id, target, writeKey(`resolve-${post.id}`, resolveGeneration, target))
      await after(answer, () => {
        lastResolved.current = Date.now()
        setResolveGeneration(resolveGeneration + 1)
      })
    })
  }

  const remove = () =>
    run('delete', async () => {
      if (!confirm) return
      const answer = await deleteVoc(post.id, post.replies.length, writeKey(`delete-${post.id}`, 0, post.id))
      await after(answer, () => setConfirm(false))
    })

  return (
    <Expander label={post.summary} open={open} onToggle={setOpen} dataKey={`voc_post_expander_${post.id}`} staleSlow={props.stale}>
      <Badge color={post.badge.color}>{post.badge.text}</Badge>
      <pre className="st-text capa-voc-body">{post.body}</pre>
      <div className="capa-voc-replies">
        {post.replies.length ? <Divider /> : null}
        {post.replies.map((item) => (
          <div key={item.id} className="capa-voc-reply" data-testid="voc-reply">
            <span className="capa-voc-avatar" aria-hidden="true">
              <Icon name="reply" />
            </span>
            <div className="capa-voc-reply-body">
              <p className="st-caption">
                {item.author} · {item.created}
              </p>
              <pre className="st-text">{item.body}</pre>
            </div>
          </div>
        ))}
      </div>
      <form
        className="capa-voc-form"
        data-key={`voc_reply_form_${post.id}`}
        onSubmit={(event) => {
          event.preventDefault()
          void submitReply()
        }}
      >
        <TextArea
          label={texts.reply ?? ''}
          value={reply}
          onChange={setReply}
          placeholder={texts.reply_placeholder}
          maxLength={view.limits.reply}
          height={view.heights.reply}
          dataKey={`voc_reply_body_${post.id}`}
        />
        <div>
          <Button type="submit" label={texts.submit_reply ?? ''} icon="reply" kind="primary" busy={busy === 'reply'} dataKey={`voc_reply_submit_${post.id}`} />
        </div>
      </form>
      <div className="capa-voc-beside" data-key={`voc_post_error_${post.id}`}>
        {beside ? <Alert kind={beside.kind}>{beside.text}</Alert> : null}
      </div>
      {/* 답변 완료 표시 · 글 지우기는 개발자만이다(등급 밖 단추는 숨김 — 벽은 서버). */}
      {view.can.manage ? (
        <div className="capa-voc-actions">
          <Button
            label={(post.resolved ? texts.unresolve : texts.resolve) ?? ''}
            icon="task_alt"
            busy={busy === 'resolve'}
            dataKey={`voc_resolve_${post.id}`}
            onClick={() => void toggleResolved()}
          />
          <Checkbox label={texts.delete_confirm ?? ''} checked={confirm} onChange={setConfirm} dataKey={`voc_delete_confirm_${post.id}`} />
          {confirm ? (
            <Button label={texts.delete ?? ''} icon="delete" busy={busy === 'delete'} dataKey={`voc_delete_${post.id}`} onClick={() => void remove()} />
          ) : null}
        </div>
      ) : null}
    </Expander>
  )
}

function FilterCard(props: { view: VocView; filter: VocFilter; setFilter: (next: VocFilter) => void; stale: 'true' | undefined }) {
  const { view, filter, setFilter } = props
  const texts = view.texts
  return (
    <SidebarCard screen={SCREEN} name="voc" label={texts.filter_card ?? ''} icon="filter_alt">
      <div className="capa-voc-filter" data-stale={props.stale}>
        <MultiSelect
          label={texts.category ?? ''}
          options={view.categories}
          value={filter.category}
          onChange={(category) => setFilter({ ...filter, category })}
          placeholder={texts.filter_category_placeholder}
          dataKey="voc_category_filter"
        />
        <SearchInput
          label={texts.search ?? ''}
          value={filter.q}
          onChange={(q) => setFilter({ ...filter, q })}
          placeholder={texts.search_placeholder}
          dataKey="voc_search"
        />
        <Toggle label={texts.open_only ?? ''} checked={filter.openOnly} onChange={(openOnly) => setFilter({ ...filter, openOnly })} dataKey="voc_open_only" />
      </div>
    </SidebarCard>
  )
}

function block(view: VocView, name: string): string | undefined {
  return (view.blocks[`${SCREEN}/${name}`] as { items: string[] } | undefined)?.items[0]
}

export default function Voc() {
  const [filter, setFilter] = useScreenValue<VocFilter>(SCREEN, 'filter', { category: [], openOnly: false, q: '' })
  const [author, setAuthor] = useScreenValue(SCREEN, 'author', '')
  const query = useVocView(filter)
  const view = query.data
  const once = useOnce()
  // 다시 읽는 동안(거르기를 바꿔 앞 목록을 둔 채 받기) 요약 줄 · 「VOC 필터」 카드 안 칸을 0.3초 뒤 흐린다 — 지금 앱은 그
  // 회차에 글 목록을 읽은 뒤에야 그 칸들을 다시 그려 낡음으로 흐린다(새 글은 팝업이라 머리 줄 단추는 진하다). 글 펼침 머리는 st.expander 기본 낡음으로 천천히 흐린다(0.5초 뒤
  // 1초 — 두 앱 장면 wait-s8late: 지금 앱 글 머리 0.93초부터 1.58초에 0.33), 카드 머리는 진하다(ui/stale.ts).
  const reading = staleMark(query)

  useEffect(() => {
    const notes = (view?.blocks[`${SCREEN}/alerts`] as { items: AlertNote[] } | undefined)?.items ?? []
    notify(notes)
  }, [view])

  return (
    <div className="capa-voc" data-testid="voc">
      <h1 className="capa-sr-only">{view ? block(view, 'title') : PAGE.title}</h1>
      {view && !view.error ? (
        // 머리 줄 — 수 한 줄(값) · 오른쪽 끝 「새 글 쓰기」(공정 Capa 상세 머리 줄 오른쪽 끝 이동 단추와 같은 자리 — UI-LAY-13). 다시 읽는
        // 동안 수 한 줄만 흐리고 단추는 진하다.
        <div className="capa-voc-head" data-key="voc_head">
          <p className="st-caption" data-key="voc_summary" data-stale={staleMark(query)}>
            {block(view, 'summary')}
          </p>
          <NewPost view={view} author={author} setAuthor={setAuthor} once={once} />
        </div>
      ) : null}
      {view ? <KeptReplies texts={view.texts} /> : null}
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {serverFailure(query.error)}
        </div>
      ) : null}
      {view?.error ? (
        <DataErrorMark code={view.error.code} text={view.error.mark} next={view.error.next} />
      ) : null}
      {view && !view.error ? (
        <>
          <FilterCard view={view} filter={filter} setFilter={setFilter} stale={reading} />
          {block(view, 'empty') ? (
            <p className="st-caption" data-stale={reading}>
              {block(view, 'empty')}
            </p>
          ) : null}
          <div className="capa-voc-posts">
            {view.posts.map((post) => (
              <PostBox key={post.id} post={post} view={view} author={author} filter={filter} once={once} stale={reading} />
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
