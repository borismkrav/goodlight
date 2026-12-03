// The settings pages replace the whole app screen, so "Back to App" needs to
// know which page the person left. `SidebarProfileMenu` passes that page in
// the router's navigation state when it opens settings. A refresh or a typed
// URL arrives with no state, and then "Back to App" goes to the plan list.

export type SettingsNavigationState = {
  returnPath: string
}

const DEFAULT_RETURN_PATH = "/plans"

// Reads the page to return to from the navigation state, which the router
// types as `unknown` because any page could have sent anything.
export function returnPathFromNavigationState(navigationState: unknown): string {
  if (typeof navigationState !== "object" || navigationState === null) {
    return DEFAULT_RETURN_PATH
  }
  const { returnPath } = navigationState as Partial<SettingsNavigationState>
  if (typeof returnPath !== "string" || returnPath === "") {
    return DEFAULT_RETURN_PATH
  }
  return returnPath
}
