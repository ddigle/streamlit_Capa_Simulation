// Purpose: 커뮤니티 화면 이름 한 곳 — 탭 열쇠 · 주소 · 사이드바 상자 이름 · 아이콘(계약 0절 — 껍데기 목록 밖 바깥 틀 전용 화면이라 서버 선언에 없다).
import { appPath } from '../../api/root.ts'

/** 탭 열쇠 · 주소 낱말(코어 화면 id · 모듈 주소 mod-… 와 겹치지 않는다). */
export const COMMUNITY_TAB = 'community'
export const COMMUNITY_PATH = appPath(`/${COMMUNITY_TAB}`)
/** 사이드바 상자 · 탭 이름. */
export const COMMUNITY_LABEL = '커뮤니티'
/** 지금 화면 선언에서 쓰지 않는 Material Symbols 이름(forum 은 VOC). */
export const COMMUNITY_ICON = 'groups'
/** 사이드바 상자 열쇠(그룹 상자 `<slug>_box` 꼴). */
export const COMMUNITY_BOX_KEY = 'community_box'
