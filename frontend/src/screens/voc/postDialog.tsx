// Purpose: VOC 새 글 팝업 — 머리 띠 「VOC」 단추(어느 화면에서나 — 보드 MB-VOC 나)가 여는 공용 팝업(st.dialog 꼴 · 제목 「새 글 쓰기」)에
// 작성자 · 분류 · 제목 · 내용 · 글 올리기 · 곁 거절 한 줄, 적던 글 초안 보관 · 되살림(VO-02). 재료(글 · 칸 한도 · 분류 · 초안 열쇠)는 VOC
// 화면과 같은 창구 · 같은 질의 키로 처음 열 때 받는다 — 껍데기가 처음 누른 뒤에야 이 부품을 싣는다(모든 화면 첫 받기에 VOC 를 부르지 않음).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { UNHANDLED_CODE } from '../../api/client.ts'
import { sendFrom } from '../../api/writeWatch.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Alert, Button, SelectBox, TextArea, TextInput } from '../../ui/controls.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { postVoc, useVocView, writeKey, type VocFilter, type VocView } from './api.ts'
import { NO_FILTER, notify, SCREEN, serverFailure, useOnce, type Beside } from './common.ts'
import './voc.css'

/** 새 글 칸 · 초안 보관 · 되살림 — 재료가 온 뒤 붙어(그 뒤로 닫혀도 붙어 있음) 처음 붙을 때 빈 폼이면 이 탭에 보관한 초안을 되살려 VO-02 를 알린다. */
function NewPost(props: { view: VocView; open: boolean; onClose: () => void }) {
  const { view } = props
  const texts = view.texts
  const queryClient = useQueryClient()
  const once = useOnce()
  // 작성자는 VOC 화면 답변 폼과 같은 칸(화면 값 — 탭을 다녀와도 남음).
  const [author, setAuthor] = useScreenValue(SCREEN, 'author', '')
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
        // 이 쓰기는 VOC 화면 몫이다 — 처리 못 한 오류(500)는 보던 화면이 아니라 VOC 탭에 적는다(지금 앱 — VOC 콜백 예외는 VOC 화면에만 선다).
        const answer = await sendFrom(SCREEN, () => postVoc(payload, writeKey('post', generation, payload)))
        notify(answer.data.notices)
        if (answer.ok) {
          lastPosted.current = Date.now()
          setTitle('')
          setBody('')
          setBeside(null)
          setGeneration(generation + 1)
          props.onClose()
          try {
            window.sessionStorage.removeItem(storageKey)
          } catch {
            // 무시
          }
        } else {
          // 거절된 제출은 적은 제목 · 내용을 지우지 않는다(2026-10-05 E2E). 처리 못 한 오류는 곁 글이 없어 팝업 전용 짧은 글을 곁 한 줄로
          // 세운다(NB-VOC-1 나) — 멈춤 판은 VOC 탭에 서고 팝업은 보던 화면 위에 열린 채라, 봉투 글(「이 화면에 …」)은 보던 화면 이야기로
          // 읽힌다(곁 줄이 비면 누른 것이 아무 일도 없는 것처럼 보인다).
          setBeside(answer.data.beside ?? (answer.code === UNHANDLED_CODE ? { kind: 'error', text: SHELL_TEXT.vocPostFailed } : null))
        }
        // 다시 받기는 기다리지 않는다 — 기다리면 거절 뒤 곧바로 고쳐 다시 누른 누름이 「진행 중」 으로 버려진다(같은 요청
        // 거름은 쓰기 열쇠가 맡는다). 열린 VOC 화면 목록 · 수 한 줄도 같은 키라 함께 다시 받는다.
        void queryClient.invalidateQueries({ queryKey: ['voc'] })
      } catch (error) {
        setBeside({ kind: 'error', text: serverFailure(error) })
      } finally {
        setBusy(false)
      }
    })

  return (
    <Dialog look="stl" size="md" title={texts.new_post ?? ''} icon="edit_note" open={props.open} onClose={props.onClose} name="voc_new_post">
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
  )
}

/** 머리 띠 「VOC」 단추의 새 글 팝업 — 재료가 오면 연다(누른 단추에 초점이 남아 닫으면 그 단추로 돌아감). 받지 못했거나 VOC 저장소가
 *  닿지 않으면(재료의 error) 같은 팝업에 그 까닭 한 줄만 선다. 재료는 열린 동안만 받는다 — 닫힌 팝업은 다른 화면의 다시 받기에 끼지 않고,
 *  다시 열면 낡은 · 실패한 답을 다시 받는다. 다시 받는 동안은 앞 까닭 글로 열지 않는다(답이 오면 글쓰기 폼이나 새 까닭 — 제목이 바뀌며
 *  깜박이지 않게, 그동안 머리 띠 진행 막대). */
export default function VocPostDialog(props: { open: boolean; onClose: () => void }) {
  // VOC 화면이 쓰는 거르기 그대로 — 같은 질의 키라 열린 VOC 화면의 받은 답을 함께 쓴다.
  const [filter] = useScreenValue<VocFilter>(SCREEN, 'filter', NO_FILTER)
  const query = useVocView(filter, props.open)
  const view = query.data
  if (view && !view.error) return <NewPost view={view} open={props.open} onClose={props.onClose} />
  return (
    <Dialog
      look="stl"
      size="md"
      title={SHELL_TEXT.vocTitle}
      icon="edit_note"
      open={props.open && !query.isFetching && (query.isError || Boolean(view?.error))}
      onClose={props.onClose}
      name="voc_new_post"
    >
      {view?.error ? (
        <DataErrorMark code={view.error.code} text={view.error.mark} next={view.error.next} />
      ) : (
        <div className="capa-data-error" role="alert">
          {serverFailure(query.error)}
        </div>
      )}
    </Dialog>
  )
}
