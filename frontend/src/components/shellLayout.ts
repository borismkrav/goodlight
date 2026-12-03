import { createContext, useContext } from "react"
import type { WindowWidthClass } from "../hooks/useWindowWidth.ts"

export type ShellLayout = {
  // How wide the browser window is. The sidebar and the session drawer behave
  // differently on a phone, a tablet and a desktop, and both read it here so
  // they agree.
  windowWidthClass: WindowWidthClass
  windowWidthPixels: number
  // The width the page leaves free on its left for the sidebar: 0 when the
  // sidebar is a menu that slides over the page (a phone), otherwise the width
  // of the icon rail or the open sidebar. The session drawer needs it to know how
  // much room is left beside the page.
  sidebarContentWidthPx: number
}

export const ShellLayoutContext = createContext<ShellLayout>({
  windowWidthClass: "expanded",
  windowWidthPixels: 1440,
  sidebarContentWidthPx: 240,
})

// What `AppShell` decided about the window, for the parts inside it.
export function useShellLayout(): ShellLayout {
  return useContext(ShellLayoutContext)
}
