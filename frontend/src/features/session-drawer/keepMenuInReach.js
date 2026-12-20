// Where a tab's ⋯ menu opens when it is too tall for the side the list picked. A list can be scrolled down to the end
// of a menu that opens downward, but never above its own top, so a menu that opens upward and does not fit there would
// lose its first entries.

/** The callback ref of the menu. A menu that opens upward (`flip-up`) past the top of the list opens downward instead,
 *  and the list scrolls until its end shows. */
export function keepMenuInReach(menu) {
  if (!menu?.classList.contains('flip-up')) return
  const list = menu.closest('.drawer-list')
  if (!list) return
  if (menu.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop >= 0) return
  menu.classList.remove('flip-up')
  list.scrollTop += Math.max(0, menu.getBoundingClientRect().bottom - list.getBoundingClientRect().bottom)
}
