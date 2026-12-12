// 생성물 — 손대지 않음 · 짓는 곳 scripts/export_session_texts.py · 값 지문 c4946ced19282033
export const SESSION = {
  "paths": {
    "login": "/auth/sso/login",
    "logout": "/auth/sso/logout",
    "refresh": "/auth/sso/refresh",
    "notice": "/capa/notice",
    "health": "/_stcore/health",
    "stage": "/_capa_stage"
  },
  "headers": {
    "reason": "X-Capa-Sso-Reason",
    "refresh": "X-Capa-Sso-Refresh",
    "refreshValue": "1",
    "stage": "X-Capa-Stage"
  },
  "times": {
    "probeWaitMs": 3000,
    "probeGapMs": 10000,
    "probeTimeoutMs": 8000,
    "unreachableAfterMs": 20000,
    "noticePollMs": 10000,
    "refreshGapMs": 300000,
    "retryGapMs": 30000,
    "staleSendMs": 30000
  },
  "useEvents": [
    "pointerdown",
    "keydown",
    "wheel",
    "touchstart"
  ],
  "bands": {
    "other": {
      "notice": "로그인이 끝나 이 탭이 서버에 다시 붙지 못합니다(오래 쓰지 않았거나, 로그인 최대 시간이 지났거나, 로그아웃했습니다). 다시 로그인하면 이 탭에서 저장하지 않은 편집은 사라집니다.",
      "label": "다시 로그인"
    },
    "denied": {
      "notice": "이 계정은 접속 명단에서 빠져 이 탭을 이어 쓸 수 없습니다. 저장하지 않은 편집은 사라집니다.",
      "label": "접속 권한 신청"
    },
    "unread": {
      "notice": "서버가 접속 명단을 읽지 못해 다시 붙지 못합니다 — 1분 뒤 「다시 로그인」 을 누르세요.",
      "label": "다시 로그인"
    },
    "legacy": {
      "notice": "통합인증 로그인이 끝나 이 탭이 서버에 다시 붙지 못합니다(오래 쓰지 않았거나 로그인 최대 시간이 지났거나 접속 명단에서 빠졌거나 이 브라우저에서 로그아웃했습니다). 다시 로그인하면 이 탭에서 저장하지 않은 편집은 사라집니다.",
      "label": "다시 로그인"
    }
  },
  "texts": {
    "restartLead": "서버를 다시 시작하는 중입니다",
    "restartTail": "끝나면 이 탭이 저절로 다시 붙습니다. 이 탭에서 저장하지 않은 편집은 사라집니다.",
    "waiting": "서버 응답을 기다리는 중입니다",
    "unreachable": "서버에 닿지 않습니다 — 다시 붙는 중",
    "blocked": "지금은 앱을 열 수 없습니다 — 서버 설정을 고치는 중입니다. 잠시 뒤 「새로고침」 을 누르세요.",
    "refreshLabel": "새로고침",
    "refreshTip": "이 탭에서 저장하지 않은 편집은 사라집니다",
    "cut": "응답이 오래 걸려 요청이 중간에 끊겼습니다 — 서버는 떠 있습니다.",
    "retry": "다시 시도",
    "busyStopped": "요청이 몰려 화면 값을 받지 못했습니다 — 서버는 떠 있습니다.",
    "lostRead": "서버 답을 받지 못했습니다 — 잠시 뒤 다시 시도하세요.",
    "lostWrite": "서버 답을 받지 못해 반영됐는지 알 수 없습니다 — 다시 불러와 확인하세요.",
    "loginEnded": "로그인이 끝났습니다 — 위 띠의 「{label}」 단추를 누르세요."
  },
  "readPosts": [
    "/admin/access-list/reread",
    "/admin/notice/check",
    "/equipment/drafts",
    "/equipment/drafts/{draft_id}/import/preview",
    "/equipment/drafts/{draft_id}/load",
    "/equipment/drafts/{draft_id}/new-unit/check",
    "/equipment/drafts/{draft_id}/new-unit/copy",
    "/equipment/manual-downtime/draft",
    "/grid-drafts",
    "/plan/workspaces",
    "/plan/workspaces/{ws}/grids/{table}",
    "/profiles/past-data/parse",
    "/reference-data/grids",
    "/scenario-mgmt/list",
    "/scenario-mgmt/register/catalog",
    "/scenario-mgmt/register/catalog/pick",
    "/scenario-mgmt/register/catalog/view",
    "/scenario-mgmt/register/csv/inspect",
    "/space/floors/{floor}/print-note",
    "/space/floors/{floor}/sheet-check",
    "/tools/qual-deadline"
  ],
  "notice": {
    "notice": "공지",
    "notice_title": "공지 — 개발자가 보낸 글 · 누르면 글 전체 · 끝 시각",
    "notice_head": "공지 · {sender} · {sent}",
    "notice_until": "{until} 까지"
  }
} as const

export type BandKind = keyof typeof SESSION.bands
