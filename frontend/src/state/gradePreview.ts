// Purpose: 「이 등급으로 보기」 — 이 탭만의 화면 값(지금 그 창의 세션 칸 grade_preview — 창을 닫거나 「끝내기」 로 끝난다).
// 모든 창구 요청에 머리(X-Capa-Preview-Grade)로 싣고, 서버가 운영 + 통합인증 켜짐의 실제 개발자일 때만 화면 판정(숨김 · 값만 ·
// 탭 목록 · 카드 표지)에 쓴다 — 쓰는 순간의 벽은 늘 실제 등급(「저장은 내 실제 등급」). 따를지는 서버가 정하므로 표지 · 끝내기는
// 서버 답(앱 정보 카드 셋째 줄)으로 그린다. 시작 · 끝내기는 모든 질의를 낡혀 화면 전체를 보는 등급으로 다시 그린다(지금 앱의 앱
// 전체 회차 — 바깥 틀은 이 값으로 화면 칸을 새로 세운다).
import type { QueryClient } from '@tanstack/react-query'
import { createStore, useStore } from 'zustand'

export type PreviewGrade = 'viewer' | 'editor' | 'manager'

export const PREVIEW_KEY = 'capa-grade-preview'
export const PREVIEW_HEADER = 'X-Capa-Preview-Grade'
const GRADES: readonly string[] = ['viewer', 'editor', 'manager']

function isPreviewGrade(value: unknown): value is PreviewGrade {
  return typeof value === 'string' && GRADES.includes(value)
}

function read(): PreviewGrade | null {
  try {
    const value = window.sessionStorage.getItem(PREVIEW_KEY)
    return isPreviewGrade(value) ? value : null
  } catch {
    return null
  }
}

function write(value: PreviewGrade | null): void {
  try {
    if (value) window.sessionStorage.setItem(PREVIEW_KEY, value)
    else window.sessionStorage.removeItem(PREVIEW_KEY)
  } catch {
    // 막힌 저장소 — 이 탭 메모리 값만 쓴다(새로고침하면 끝난다).
  }
}

export const gradePreviewStore = createStore<{ grade: PreviewGrade | null }>(() => ({ grade: read() }))

export function useGradePreview(): PreviewGrade | null {
  return useStore(gradePreviewStore, (state) => state.grade)
}

/** 요청 머리에 실을 등급(없으면 null). */
export function previewGrade(): PreviewGrade | null {
  return gradePreviewStore.getState().grade
}

function set(value: PreviewGrade | null): void {
  write(value)
  gradePreviewStore.setState({ grade: value })
}

/** 「보기」 — 고른 등급으로 이 탭의 화면을 다시 그린다(고를 수 없는 값은 받지 않는다). */
export function startPreview(client: QueryClient, grade: string): void {
  if (!isPreviewGrade(grade)) return
  set(grade)
  void client.invalidateQueries()
}

/** 앱 정보 카드 「끝내기」 — 실제 등급의 화면으로 돌아온다. */
export function endPreview(client: QueryClient): void {
  set(null)
  void client.invalidateQueries()
}

/** 「탭 복제」 로 베껴 온 값을 버린다(이 창만 — 복제한 탭은 새 창이다). */
export function forgetPreview(): void {
  set(null)
}
