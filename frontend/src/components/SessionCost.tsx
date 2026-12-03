import type { TokenUsage } from "../api/types.ts"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

function formatTokenCount(tokenCount: number): string {
  return tokenCount.toLocaleString()
}

export function formatCostUsd(costUsd: string): string {
  const cost = Number(costUsd)
  return cost.toLocaleString(undefined, {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

// The "Cost" line of a session, with a help icon that explains the cost and shows
// the token counts on hover. The tooltip says in plain words what a token is,
// because "token" means nothing to most photographers. Both the reply box and the read-only notice draw it, so every session
// shows its cost whether or not it takes replies.
export function SessionCost({ tokenUsage }: { tokenUsage: TokenUsage }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-body-lg font-medium text-primary">Cost: {formatCostUsd(tokenUsage.cost_usd)}</span>
      <div className="group relative inline-flex items-center">
        <Button
          type="button"
          aria-label="What this cost is"
          className="flex cursor-pointer items-center text-outline transition-colors hover:text-on-surface"
        >
          <MaterialIcon size="xs" name="help" />
        </Button>
        <div className="pointer-events-none absolute top-1/2 left-full layer-tooltip ml-2 hidden -translate-y-1/2 flex-col gap-1 rounded-shape-sm border border-surface-container-highest bg-surface-container-high px-3 py-2 text-label-md whitespace-nowrap text-on-surface shadow-floating group-hover:flex">
          <span>What the assistant's replies in this session have cost.</span>
          <span>Read: {formatTokenCount(tokenUsage.input_tokens)} tokens (pieces of words)</span>
          <span>Written: {formatTokenCount(tokenUsage.output_tokens)} tokens</span>
        </div>
      </div>
    </div>
  )
}
