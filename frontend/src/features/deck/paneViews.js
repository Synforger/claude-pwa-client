// Which view fills each seat of the Deck screen. A seat holds the views that belong to it (the task seat the list, the kanban and the gantt,
// the calendar seat the week and the month) and a screen is added to a seat by one line in the seat's own file.

import CalendarSeat from './CalendarSeat.jsx'
import TaskSeat from './TaskSeat.jsx'
import YourTurn from './YourTurn.jsx'

export const PANE_VIEWS = {
  your_turn: YourTurn,
  tasks: TaskSeat,
  calendar: CalendarSeat,
}
