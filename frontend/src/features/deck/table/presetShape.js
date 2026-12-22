// The view a preset keeps (`GET`/`PUT /deck/operator/view-presets`, snake_case) and the choices of the face (viewShape.js) it is made of and puts back: out of the kind the seat shows, the split and the choices of
// the face a preset's view, and out of a preset's view the kind, the split and the choices again, each value taken only when it has the right shape. No screen, no request.

import { DEFAULT_OPEN_LEVELS } from '../boardData.js'
import { KINDS, readTableView } from './viewShape.js'

/** The filters of the saved view and the choices of the split they come from: the saved view calls the books step `book`. */
const FILTER_OF_SPLIT = { agent: 'agent', machine: 'machine', kind: 'book', tier: 'tier' }
const ALL_WORD = 'all'

/** The filters of a saved view out of the split: a step that lets everything through is left out, the others name the one value chosen. */
export const filtersOf = (split) => Object.fromEntries(Object.entries(FILTER_OF_SPLIT).filter(([step]) => split[step] && split[step] !== ALL_WORD).map(([step, name]) => [name, [split[step]]]))

/** The split a saved view's filters make: a filter that is not there lets everything through. */
export const splitOf = (filters) => Object.fromEntries(Object.entries(FILTER_OF_SPLIT).map(([step, name]) => [step, Array.isArray(filters?.[name]) && typeof filters[name][0] === 'string' ? filters[name][0] : ALL_WORD]))

/** The view a preset keeps, out of the kind the seat shows, the split (the four filters) and the choices of the face. `columns` is null while the columns follow the row kind and the headings. */
export function presetViewOf({ kind, split, display }) {
  return {
    kind,
    filters: filtersOf(split),
    row_kind: display.rowKind,
    group: [...display.tableGroup],
    sort: display.tableSort.map((part) => ({ ...part })),
    columns: display.columns ? [...display.columns] : null,
    closed_mode: display.closedMode,
    show_requests: display.showRequests,
    show_provisional: display.showProvisional,
    show_cancelled: display.showCancelled,
    label_split: display.labelSplit,
    show_loose: display.showLoose,
    inside_order: display.insideOrder,
    place_order: { ...display.placeOrder },
    label_order: display.labelOrder,
    done_order: display.doneOrder,
    machine_order: display.machineOrder,
    open_levels: { ...display.openLevels },
    requests_as_cards: display.showSubtasks,
  }
}

/**
 * What a preset's view puts back: the kind of the seat, the split and the choices of the face (with the kinds opened at first and the requests as cards); null when it is not a view.
 * @returns {{ kind: string, split: object, display: ReturnType<typeof readTableView> & { openLevels: Record<string, boolean>, showSubtasks: boolean } } | null}
 */
export function appliedOfPreset(view) {
  if (!view || typeof view !== 'object' || !KINDS.includes(view.kind)) return null
  const levels = view.open_levels && typeof view.open_levels === 'object' ? view.open_levels : {}
  return {
    kind: view.kind,
    split: splitOf(view.filters),
    display: {
      ...readTableView({
        rowKind: view.row_kind, closedMode: view.closed_mode, showCancelled: view.show_cancelled, showProvisional: view.show_provisional, showRequests: view.show_requests,
        labelSplit: view.label_split, showLoose: view.show_loose, insideOrder: view.inside_order, placeOrder: view.place_order, labelOrder: view.label_order, doneOrder: view.done_order, machineOrder: view.machine_order, columns: view.columns, tableSort: view.sort, tableGroup: view.group, groupChosen: true,
      }),
      openLevels: Object.fromEntries(Object.entries(DEFAULT_OPEN_LEVELS).map(([level, open]) => [level, typeof levels[level] === 'boolean' ? levels[level] : open])),
      showSubtasks: view.requests_as_cards === true,
    },
  }
}
