// Purpose: 시험 — topicParticle — 지금 korean_particle.topic_particle 과 같은 답.
import { describe, expect, it } from 'vitest'
import { topicParticle } from './particle.ts'

describe('topicParticle — 지금 korean_particle.topic_particle 과 같은 답', () => {
  it.each([
    ['공정', '은'],
    ['Mold', '은(는)'],
    ['PMC', '는'],
    ['HBM', '은'],
    ['셋업 B', '는'],
    ['가정 R', '은'],
    ['r3', '은'],
    ['r2', '는'],
    ['C1 1F', '는'],
    ['DuckDB', '는'],
    ['50%', '는'],
    ['USER', '은(는)'],
    ['「언더필」', '은'],
  ])('%s → %s', (word, particle) => {
    expect(topicParticle(word)).toBe(particle)
  })
})
