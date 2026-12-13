// The band at the top of a conversation that is the fork of one question of "your turn": which question the conversation is for, and what the question says
// (conclusion, recommendation, candidates, due). It is there from the moment the screen moves to the fork, before the claude of the fork has said a word, so
// the old talk of the tab it was made from is never taken for the topic. Nothing is drawn for any other conversation.

import { useT } from '../../i18n/t.js'
import { useQuestionBrief } from './useQuestionBrief.js'
import './QuestionBand.css'

export default function QuestionBand() {
  const t = useT()
  const brief = useQuestionBrief()
  if (!brief || !brief.title) return null
  const lines = [
    ['conclusion', brief.conclusion, 'deck.question_band_conclusion'],
    ['recommendation', brief.recommendation, 'deck.question_band_recommendation'],
    ['candidates', brief.candidates, 'deck.question_band_candidates'],
    ['due', brief.due, 'deck.question_band_due'],
  ].filter(([, text]) => text)
  return (
    <section className="deck-question-band" data-testid="deck-question-band">
      <h3 className="deck-question-band-title" data-testid="deck-question-band-title">{t('deck.question_band_title', { title: brief.title })}</h3>
      {lines.map(([name, text, key]) => <p key={name} className="deck-question-band-line" data-testid={`deck-question-band-${name}`}>{t(key, { text })}</p>)}
    </section>
  )
}
