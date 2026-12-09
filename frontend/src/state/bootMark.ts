// Purpose: 서버 재시작 알림(GL-07) 판정 — 이 브라우저 탭(sessionStorage)에 적어 둔 앞 부트 표지와 서버가 준 표지를 견준다.
// 지금 알림 칸 JS(alert_center bootChanged)와 같은 뜻: 앞 표지가 있고 다를 때만 참이고, 견준 뒤 지금 표지로 고쳐 적는다. 첫 접속 · 새 탭(앞
// 표지 없음) · 같은 프로세스(표지 같음) · 저장소가 막힌 브라우저는 거짓이다.
export const BOOT_MARK_KEY = 'capa-boot-mark-v1'

function read(): string | null {
  try {
    return window.sessionStorage.getItem(BOOT_MARK_KEY)
  } catch {
    return null
  }
}

function write(mark: string): void {
  try {
    window.sessionStorage.setItem(BOOT_MARK_KEY, mark)
  } catch {
    // 저장소가 막힌 브라우저 — 다음 견줌도 앞 표지가 없어 거짓이다.
  }
}

/** 서버 프로세스가 바뀌었나 — 바뀌었으면 참(그 탭에서 한 번). 표지가 없으면 거짓이고 적지 않는다. */
export function bootChanged(mark: string | null | undefined): boolean {
  if (!mark) return false
  const before = read()
  if (before === mark) return false
  write(mark)
  return typeof before === 'string' && before !== ''
}
