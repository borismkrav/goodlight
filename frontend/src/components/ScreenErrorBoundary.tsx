import { Component, type ErrorInfo, type ReactNode } from "react"
import { useLocation } from "react-router-dom"
import { Button } from "./Button.tsx"
import { ErrorMessage } from "./ErrorMessage.tsx"
import {
  newFailureState,
  noFailureState,
  stateForResetKey,
  type ErrorBoundaryState,
} from "./errorBoundaryState.ts"
import { PAGE_CONTENT_WIDTH_CLASS_NAME } from "./pageWidth.ts"

// Where the failure message is drawn.
// - "inside_page": in the place of the page or tab that failed, so everything
//   around it (the sidebar, the session panel, the plan's title and tab bar) stays.
// - "whole_window": over the full window, for a failure above every layout,
//   with a button that reloads the page.
export type ErrorFallbackPlacement = "inside_page" | "whole_window"

type ScreenErrorBoundaryProps = {
  // Identifies the screen. When it changes (the person goes to another page or
  // tab), a failure is cleared and the new screen is drawn.
  resetKey: string
  // The sentence shown when the screen could not be drawn, such as "This tab
  // could not be shown."
  message: string
  placement: ErrorFallbackPlacement
  children: ReactNode
}

// Catches an error thrown while a screen below it is drawn, and shows `message`
// with a Try again button in its place. React unmounts the whole app when an
// error is thrown during drawing and nothing catches it, so one unreadable value
// in one chart would leave a completely white window with no menu and no
// message. With a boundary at each level, the failure stays inside the part that
// failed. A boundary has to be a class: React offers no hook for it.
class ScreenErrorBoundary extends Component<ScreenErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = noFailureState

  static getDerivedStateFromProps(
    props: ScreenErrorBoundaryProps,
    state: ErrorBoundaryState,
  ): ErrorBoundaryState | null {
    const nextState = stateForResetKey({ state, resetKey: props.resetKey })
    return nextState === state ? null : nextState
  }

  // React calls this the moment a screen below throws. The boundary cannot read
  // its props here, so the failure has no screen named yet; the next pass
  // through `getDerivedStateFromProps` names it.
  static getDerivedStateFromError(): ErrorBoundaryState {
    return newFailureState
  }

  // Leaves a trace in the browser console, because the message on screen does
  // not say what went wrong.
  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error("A screen could not be drawn.", error, errorInfo.componentStack)
  }

  render(): ReactNode {
    if (!this.state.hasFailed) {
      return this.props.children
    }
    const retry = () => this.setState(noFailureState)
    if (this.props.placement === "whole_window") {
      return (
        <div className="flex min-h-screen items-center justify-center bg-surface-container-lowest px-layout-margin">
          <div className="flex w-full max-w-reading flex-col items-start gap-4">
            <ErrorMessage message={this.props.message} onRetry={retry} />
            <Button
              type="button"
              onClick={() => window.location.reload()}
              className="h-control-md cursor-pointer rounded-shape-sm px-4 text-label-lg font-semibold text-primary transition-colors hover:bg-surface-container-high"
            >
              Reload the page
            </Button>
          </div>
        </div>
      )
    }
    return (
      <div className={`${PAGE_CONTENT_WIDTH_CLASS_NAME} px-layout-margin py-6`}>
        <ErrorMessage message={this.props.message} onRetry={retry} />
      </div>
    )
  }
}

type RouteErrorBoundaryProps = {
  message: string
  placement: ErrorFallbackPlacement
  children: ReactNode
}

// A `ScreenErrorBoundary` that resets whenever the address changes, which is
// what a route or a plan tab is. Use it below the router.
export function RouteErrorBoundary({ message, placement, children }: RouteErrorBoundaryProps) {
  const { pathname } = useLocation()
  return (
    <ScreenErrorBoundary resetKey={pathname} message={message} placement={placement}>
      {children}
    </ScreenErrorBoundary>
  )
}
