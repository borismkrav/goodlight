import { ErrorMessage } from "./ErrorMessage.tsx"

type ServerUnreachableScreenProps = {
  // Asks the server about the remembered profile again.
  onRetry: () => void
}

// The full-window screen `RequirePerson` shows when the server gave no answer
// about the remembered profile (timeout, network down, server error). It says
// what happened and offers Retry. The profile is not forgotten, so when the
// server is back one press of Retry opens the app where the person left off,
// instead of sending them to the profile picker as if the profile were gone.
export function ServerUnreachableScreen({ onRetry }: ServerUnreachableScreenProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-container-lowest px-layout-margin">
      <div className="w-full max-w-reading">
        <ErrorMessage message="Could not reach the server." onRetry={onRetry} />
      </div>
    </div>
  )
}
