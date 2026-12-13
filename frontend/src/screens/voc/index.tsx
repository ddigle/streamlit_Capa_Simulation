// Purpose: VOC — 지금 앱 app_pages/voc.py 와 같은 글 · 동작, 자리는 작업 면 우선(D3-Q5 줄 4 · 보드 MB-VOC 나).
// 맨 위 수 한 줄(값) → 「적어 둔 답변」 칸 → 글마다 펼침 상자(배지 · 본문 · 답글 · 답변 폼(작성자 · 답변) · 곁 거절 칸 · 개발자만 답변 완료 · 삭제 확인),
// 사이드바에는 「VOC 필터」 카드. 「새 글 쓰기」 는 화면이 아니라 머리 띠 「VOC」 단추가 어느 화면에서나 여는 팝업이다(screens/voc/postDialog).
// 글 · 수 · 거르기는 서버가 짓고(결정 4), 쓰기는 지금 저장소 함수를 부르는 새 서버 창구로 보낸다(결정 1). 검색어 · 거르기 · 펼침 · 적던
// 글은 화면 값 칸에 두어 탭을 다녀와도 남는다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { AlertNote } from '../../api/types.ts'
import type { WriteAnswer } from '../../api/write.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import {
  Alert,
  Badge,
  Button,
  Checkbox,
  Divider,
  Expander,
  MultiSelect,
  SearchInput,
  TextArea,
  TextInput,
  Toggle,
} from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import {
  deleteVoc,
  replyVoc,
  resolveVoc,
  useVocView,
  writeKey,
  type VocFilter,
  type VocPost,
  type VocView,
  type WriteResult,
} from './api.ts'
import { NO_FILTER, notify, PAGE, SCREEN, serverFailure, useOnce, type Beside } from './common.ts'
import { keptStore, useKept } from './kept.ts'
import './voc.css'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { staleMark } from '../../ui/stale.ts'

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

function PostBox(props: {
  post: VocPost
  view: VocView
  author: string
  setAuthor: (value: string) => void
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
        {/* 작성자 — 새 글 팝업과 같은 칸 값(지금 앱은 화면 위 작성자 한 칸을 새 글 · 답변이 함께 쓴다). 새 글 칸이 머리 띠 팝업으로 간 뒤로
            화면에는 작성자 칸이 없어 답변이 늘 「작성자를 입력하세요.」 로 거절됐다 — 답변 폼 안에 같은 칸을 둔다. */}
        <TextInput
          label={texts.author ?? ''}
          value={author}
          onChange={props.setAuthor}
          placeholder={texts.author_placeholder}
          maxLength={view.limits.author}
          help={texts.author_help}
          dataKey={`voc_reply_author_${post.id}`}
        />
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
  const [filter, setFilter] = useScreenValue<VocFilter>(SCREEN, 'filter', NO_FILTER)
  // 작성자 — 새 글 팝업 · 답변 폼이 같은 칸 값(지금 앱 작성자는 폼 밖 한 칸).
  const [author, setAuthor] = useScreenValue(SCREEN, 'author', '')
  const query = useVocView(filter)
  const view = query.data
  const once = useOnce()
  // 다시 읽는 동안(거르기를 바꿔 앞 목록을 둔 채 받기) 요약 줄 · 「VOC 필터」 카드 안 칸을 0.3초 뒤 흐린다 — 지금 앱은 그
  // 회차에 글 목록을 읽은 뒤에야 그 칸들을 다시 그려 낡음으로 흐린다. 글 펼침 머리는 st.expander 기본 낡음으로 천천히 흐린다(0.5초 뒤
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
        // 첫 줄은 수 한 줄(값)만 — 「새 글 쓰기」 는 머리 띠 「VOC」 단추의 팝업이다(보드 MB-VOC 나 · UI-LAY-13). 다시 읽는 동안 흐린다.
        <p className="st-caption capa-voc-summary" data-key="voc_summary" data-stale={staleMark(query)}>
          {block(view, 'summary')}
        </p>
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
              <PostBox key={post.id} post={post} view={view} author={author} setAuthor={setAuthor} filter={filter} once={once} stale={reading} />
            ))}
          </div>
        </>
      ) : null}
    </div>
  )
}
