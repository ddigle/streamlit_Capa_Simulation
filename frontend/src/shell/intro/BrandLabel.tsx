// Purpose: 사이드바 머리칸의 앱 이름 라벨 — 심볼 옆 두 줄 이름과 오른쪽 Summary 단추(요약 막대 그림).
// 누르면 입장 화면 Summary 가 열린다(지금
// intro_summary.summary_label_script 가 끼워 넣던 단추와 같은 조각 · 같은 서식 — 서버가 싣는다). 누를 수 있는지와 풍선은 입장 화면
// JS(window.__capaIntro.decorate)가 정한다 — 요약 데이터를 가진 쪽이다. 그래서 aria-disabled · title 은 처음 한 번만 달고 React 가
// 다시 쓰지 않는다. 라벨에 손이 가면(올림 · 초점) 받은 지 30초가 지난 요약을 다시 받아 둔다(지금 RECHECK_SECONDS — 가정).
import { useQueryClient } from '@tanstack/react-query'
import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { useApp } from '../../state/app.ts'
import { introApi } from './intro.ts'
import { INTRO_SUMMARY_KEY, useIntroShell } from './IntroIsland.tsx'

const RECHECK_MS = 30_000

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`)
}

export function BrandLabel(props: { fallback: ReactNode }) {
  const shell = useIntroShell()
  const theme = useApp((state) => state.theme)
  const queryClient = useQueryClient()
  const button = useRef<HTMLButtonElement>(null)
  const label = shell.data?.label

  useLayoutEffect(() => {
    const node = button.current
    if (!node || !label) return
    if (!node.hasAttribute('aria-disabled')) {
      node.setAttribute('aria-disabled', 'true')
      node.title = label.waiting
    }
    introApi()?.decorate?.(node)
  }, [label])

  if (!label) return <>{props.fallback}</>
  const freshen = () => {
    const state = queryClient.getQueryState(INTRO_SUMMARY_KEY)
    if (state && state.fetchStatus === 'idle' && Date.now() - state.dataUpdatedAt > RECHECK_MS) {
      void queryClient.refetchQueries({ queryKey: INTRO_SUMMARY_KEY })
    }
  }
  const name = `${label.icon}<span class="capa-brand-text"><span class="capa-brand-word">${escapeHtml(label.brand)}</span><span class="capa-brand-sub">${escapeHtml(label.subtitle)}</span></span>`
  return (
    <>
      <style>{theme === 'dark' ? label.css.dark : label.css.light}</style>
      <button
        ref={button}
        id={label.id}
        type="button"
        aria-label={label.aria}
        onPointerEnter={freshen}
        onFocus={freshen}
        onClick={(event) => {
          const node = event.currentTarget
          if (node.getAttribute('aria-disabled') === 'true') return
          introApi()?.openSummary?.(node)
        }}
      >
        <span className="capa-brand-name" dangerouslySetInnerHTML={{ __html: name }} />
        <span className="capa-brand-hint" aria-hidden="true" dangerouslySetInnerHTML={{ __html: label.hint }} />
      </button>
    </>
  )
}
