// Which view fills each seat of the Deck screen. A screen is added to a seat by one line here and its own files.

import GanttView from './GanttView.jsx'
import KanbanView from './KanbanView.jsx'
import ListView from './ListView.jsx'
import MonthView from './MonthView.jsx'
import WeekView from './WeekView.jsx'
import YourTurn from './YourTurn.jsx'

export const PANE_VIEWS = {
  your_turn: YourTurn,
  list: ListView,
  kanban: KanbanView,
  gantt: GanttView,
  week: WeekView,
  month: MonthView,
}
