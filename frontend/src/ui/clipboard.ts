// Purpose: 클립보드 쓰기 한 곳 — 보안 연결의 navigator.clipboard 만 쓰고, 막히면 부르는 쪽이 글을 고른 칸으로 편다.
// execCommand('copy') 는 쓰지 않는다 — 막힌 클립보드에서도 참을 돌려 「복사했습니다」 가 거짓이 된다. 글은 서버로 보내지 않는다.
// 클립보드는 부를 때마다 본다(모듈을 읽을 때 한 번 재 두지 않는다 — 시험 · 연결 바뀜이 그대로 든다).

/** 이 문서에서 navigator.clipboard.writeText 를 믿을 수 있나 — 보안 연결이고 writeText 가 있을 때만 참. 읽다가 예외면 거짓. */
export function clipboardAvailable(): boolean {
  try {
    return window.isSecureContext && typeof navigator.clipboard?.writeText === 'function'
  } catch {
    return false
  }
}

/** 클립보드에 넣기 — 되면 `done`, 막히면(보안 연결 아님 · 거절 · 예외) `fallback`. */
export function writeClipboard(text: string, done: () => void, fallback: () => void): void {
  let clip: Clipboard | null = null
  try {
    clip = clipboardAvailable() ? navigator.clipboard : null
  } catch {
    clip = null
  }
  if (!clip) {
    fallback()
    return
  }
  try {
    clip.writeText(text).then(done, fallback)
  } catch {
    fallback()
  }
}
