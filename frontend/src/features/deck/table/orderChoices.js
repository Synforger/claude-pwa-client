// The choices of an order that the face gives where the table used to fix it: what stands first inside a heading, how the headings of labels stand, how the done column of the kanban runs and which machine's rows stand
// first (how the boxes of a cell stand is placeOrder.js). Each list is the values a choice can take, the first being the value it has until the face chooses. No screen, no request.

/** What stands first inside a heading: the headings under it, or the rows tied to it directly. */
export const INSIDE_ORDERS = ['headings', 'rows']
/** How the headings of labels stand: by name, or the one with the most open rows first (the heading for no label is always last). */
export const LABEL_ORDERS = ['name', 'open']
/** How the done column of the kanban runs: the one done last first, or the one done first. */
export const DONE_ORDERS = ['newest', 'oldest']
/** Which machine's rows stand first when the rows of several machines are shown apart: this machine's, or the others'. */
export const MACHINE_ORDERS = ['first', 'last']
