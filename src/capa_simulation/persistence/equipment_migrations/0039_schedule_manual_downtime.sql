-- Purpose: 입력 비가동 대수를 설비 시나리오 일정 리비전이 소유하는 표로 두고, 지금 공용 값(0032)을 모든 일정 리비전에 복사한 뒤 리비전마다 값 지문과 이관한 공용 version 을 남긴다.

-- 칸 하나 = 그 일정 리비전의 (공정, 생산월) 입력 비가동 대수. 뜻은 0032 의 칸과 같다(공정 = 원본 공정명, 달 = `YYYYMM` 생산월, 환산 대수).
-- 일정 리비전의 다른 내용 표(0027·0031)처럼 넣기만 하고 고치지 않는다 — 저장은 새 리비전이다. 빈칸·0 은 행을 두지 않는다. 외래 키는
-- 두지 않는다(0027 과 같은 까닭). 소유 칸은 `schedule_revision_id` 다.
CREATE TABLE IF NOT EXISTS equipment_ops.equipment_schedule_manual_downtime (
    schedule_revision_id VARCHAR NOT NULL,
    process_name VARCHAR NOT NULL CHECK (process_name <> ''),
    production_month INTEGER NOT NULL CHECK (production_month % 100 BETWEEN 1 AND 12),
    units DOUBLE NOT NULL CHECK (units > 0),
    PRIMARY KEY (schedule_revision_id, process_name, production_month)
);

-- 그 리비전 입력 비가동의 지문(칸이 없어도 빈 벌의 지문을 적는다). 이 번호 뒤의 코드가 모든 새 리비전에 채운다 — NULL 은 이 번호를 모르는
-- 코드(앞 판으로 되돌린 동안)가 쓴 리비전 하나만 뜻하고, 읽는 쪽이 앞 리비전 값을 잇는다. 식은 `services/manual_downtime.py` 의
-- `manual_downtime_hash` 와 같다 — (공정, 달) 차례로 「공정 US 달 US 대수 × 10^6 정수」 를 RS 로 이은 글의 md5.
ALTER TABLE equipment_ops.equipment_schedule_revision ADD COLUMN manual_downtime_hash VARCHAR;
-- 이관이 값을 복사해 온 공용 version(0032 머리 — 저장한 적이 없으면 0). 이 번호 뒤에 쓴 리비전은 NULL 이다.
ALTER TABLE equipment_ops.equipment_schedule_revision ADD COLUMN manual_downtime_shared_version INTEGER;

-- 지금 공용 값을 모든 일정 리비전(보관 시나리오·이관 리비전 포함)에 복사한다. 옮긴 값이 모두 결정적이라 동기화로 받은 DB 를 다른 PC 가 다시
-- 이관해도 같은 행이 나온다. 0032 의 세 표는 지우지 않는다 — 이 뒤로는 최신 공식 발행의 값을 비추는 거울이다(앞 판 코드가 읽는다).
--
-- 앱이 쓴 공용 칸은 그대로 옮겨지고, 손으로 넣은 행만 앞 판이 읽던 대로 다듬는다: 공정 이름 앞뒤 빈칸을 떼고(파이썬 `str.strip()` 이 떼는
-- 글자 — 모든 빈칸 갈래 · 제어 빈칸) 빈 이름을 버린다. 떼면 겹치는 이름은 앞 판이 두 줄을 모두 가용에서 뺐으므로 더한다. 값은 저장
-- 자리(소수 여섯째)로 맞추고 0 이 되는 칸은 두지 않는다.
INSERT INTO equipment_ops.equipment_schedule_manual_downtime (
    schedule_revision_id, process_name, production_month, units
)
SELECT s.schedule_revision_id, m.process_name, m.production_month, m.units
FROM equipment_ops.equipment_schedule_revision s
CROSS JOIN (
    SELECT t.process_name, t.production_month, round(sum(t.units), 6) AS units
    FROM (
        SELECT
            regexp_replace(
                process_name,
                '^[\s\p{Z}\x{0B}\x{1C}-\x{1F}\x{85}]+|[\s\p{Z}\x{0B}\x{1C}-\x{1F}\x{85}]+$', '', 'g'
            ) AS process_name,
            production_month,
            units
        FROM equipment_ops.manual_downtime
        WHERE units > 0 AND isfinite(units)
    ) t
    WHERE t.process_name <> ''
    GROUP BY t.process_name, t.production_month
    HAVING round(sum(t.units), 6) > 0
) m;

-- 지문은 공용 표가 아니라 방금 그 리비전에 넣은 칸으로 잰다 — 칸과 지문이 어긋날 수 없다.
UPDATE equipment_ops.equipment_schedule_revision AS s
SET manual_downtime_hash = (
        SELECT md5(COALESCE(string_agg(
            m.process_name || chr(31) || CAST(m.production_month AS VARCHAR) || chr(31)
                || CAST(CAST(round(m.units * 1000000) AS BIGINT) AS VARCHAR),
            chr(30) ORDER BY m.process_name, m.production_month
        ), ''))
        FROM equipment_ops.equipment_schedule_manual_downtime m
        WHERE m.schedule_revision_id = s.schedule_revision_id
    ),
    manual_downtime_shared_version = COALESCE(
        (SELECT p.version FROM equipment_ops.manual_downtime_profile p WHERE p.profile_id = 1), 0
    );
