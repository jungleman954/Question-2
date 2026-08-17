export type QuestionType = 'single' | 'multiple' | 'judgment' | 'short'

export interface Question {
  id: string
  originalNumber: number | string
  type: QuestionType
  stem: string
  options: Record<string, string>
  correctAnswer: string
  chapter: string
  category: string
  sourceSheet: string
  sourceRow: number
}

export interface AnswerRecord {
  selected: string[]
  correct: boolean | null
  answeredAt: string
  selfAssessment?: 'viewed' | 'mastered' | 'unmastered'
}

export interface PracticeState {
  answers: Record<string, AnswerRecord>
  wrongIds: string[]
  favoriteIds: string[]
  totalAttempts: number
  correctAttempts: number
}

export interface ExamState {
  questionIds: string[]
  answers: Record<string, string[]>
  submitted: boolean
  startedAt: string | null
}
