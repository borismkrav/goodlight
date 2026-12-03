/**
 * Tailwind classes that set the content width shared by the Plans, Plan and Gear pages.
 *
 * `max-w-page` caps the page at 80rem and `mx-auto` centers it. `@container/page`
 * marks this element as the page container: the `page-medium:` and
 * `page-expanded:` variants and the `layout-grid` class inside it read its width
 * to pick 4, 8 or 12 columns. The container is this capped wrapper, not the
 * window, because the sidebar and the session drawer take room from the page and
 * the window is then wider than the page.
 */
export const PAGE_CONTENT_WIDTH_CLASS_NAME = "@container/page mx-auto w-full max-w-page"
