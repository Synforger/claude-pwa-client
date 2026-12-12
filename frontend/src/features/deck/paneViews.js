// Which view fills each seat of the Deck screen. A screen is added to a seat by one line here and its own files.

import ListView from './ListView.jsx'
import TodayView from './TodayView.jsx'
import WeekView from './WeekView.jsx'
import YourTurn from './YourTurn.jsx'

export const PANE_VIEWS = {
  your_turn: YourTurn,
  list: ListView,
  today: TodayView,
  week: WeekView,
}
