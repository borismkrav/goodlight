// The look of a floating menu, shared by every menu that opens over a page: the
// "more options" menu of a card or a row, and the Pinterest panel's right-click
// menu. One place holds it so the menus stay the same when the design changes.

// The panel of the menu: a rounded surface with a floating shadow, on the menu layer.
// The width is separate, so a menu with longer labels can be wider.
export const FLOATING_MENU_CLASS_NAME =
  "layer-menu flex flex-col rounded-shape-md border border-surface-container-high/60 bg-surface-container-high py-2 shadow-floating backdrop-blur-xl"

// The width of the "more options" menu. It is 13rem; `OptionsMenuButton` positions
// its floating copy with the same number in pixels.
export const FLOATING_MENU_WIDTH_CLASS_NAME = "w-52"

// One row of the menu. The caller adds the text and hover colors.
export const MENU_ITEM_CLASS_NAME =
  "flex w-full cursor-pointer items-center gap-3 px-4 py-2 text-left text-body-md transition-colors"
