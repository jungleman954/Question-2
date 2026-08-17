import type { ExamState, PracticeState } from '../types'

const storageKey = (questionBankId: string) => `question-drilling-${questionBankId}-progress-v1`
const examStorageKey = (questionBankId: string) => `question-drilling-${questionBankId}-exam-v1`

export const emptyPracticeState = (): PracticeState => ({
  answers: {},
  wrongIds: [],
  favoriteIds: [],
  totalAttempts: 0,
  correctAttempts: 0,
})

export function loadPracticeState(questionBankId: string): PracticeState {
  try {
    const raw = localStorage.getItem(storageKey(questionBankId))
    if (!raw) return emptyPracticeState()
    const parsed = JSON.parse(raw) as Partial<PracticeState>
    return {
      answers: parsed.answers ?? {},
      wrongIds: parsed.wrongIds ?? [],
      favoriteIds: parsed.favoriteIds ?? [],
      totalAttempts: parsed.totalAttempts ?? 0,
      correctAttempts: parsed.correctAttempts ?? 0,
    }
  } catch {
    return emptyPracticeState()
  }
}

export function savePracticeState(questionBankId: string, state: PracticeState) {
  localStorage.setItem(storageKey(questionBankId), JSON.stringify(state))
}

export function clearPracticeState(questionBankId: string) {
  localStorage.removeItem(storageKey(questionBankId))
}

export const emptyExamState = (): ExamState => ({
  questionIds: [],
  answers: {},
  submitted: false,
  startedAt: null,
})

export function loadExamState(questionBankId: string): ExamState {
  try {
    const raw = localStorage.getItem(examStorageKey(questionBankId))
    if (!raw) return emptyExamState()
    const parsed = JSON.parse(raw) as Partial<ExamState>
    return {
      questionIds: parsed.questionIds ?? [],
      answers: parsed.answers ?? {},
      submitted: parsed.submitted ?? false,
      startedAt: parsed.startedAt ?? null,
    }
  } catch {
    return emptyExamState()
  }
}

export function saveExamState(questionBankId: string, state: ExamState) {
  localStorage.setItem(examStorageKey(questionBankId), JSON.stringify(state))
}

export function clearExamState(questionBankId: string) {
  localStorage.removeItem(examStorageKey(questionBankId))
}
