// Purpose: 모듈 창(iframe)이 바깥 틀에 알리는 사건 이름과 꼴 — 모듈 창 조각(ModuleWindows)이 내고 로그인 연장 · 세션 띠가 듣는다.
// 바깥 틀이 모듈 화면 조각을 들이지 않고 이름만 나눠 쓰게 여기 둔다.

/** 창 안 사람 입력 — 이 문서(window)에 내는 사건 이름. detail 은 { module }. 바깥 틀의 로그인 연장 판정이 사람 입력으로 센다. */
export const MODULE_INPUT_EVENT = 'capa:module-input'
/** 창 연결 · 오류 창 — 이 문서(window)에 내는 사건 이름. detail 은 ModuleConnectionDetail. 바깥 틀 띠가 맡는다. */
export const MODULE_CONNECTION_EVENT = 'capa:module-connection'

/** 창 연결 사건 — lost(연결 끊김 · retrying 이면 다시 붙는 중), back(끊겼다 다시 붙음), error(창 안 Streamlit 이 띄우려던 오류 창 —
 *  제목 error · 글 message, 「Connection error」 는 다시 붙기를 그만둔 것). */
export type ModuleConnectionDetail =
  | { module: string; state: 'lost'; retrying: boolean }
  | { module: string; state: 'back' }
  | { module: string; state: 'error'; error: string; message: string }
