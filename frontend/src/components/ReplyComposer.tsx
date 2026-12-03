import {
  type ChangeEvent,
  type FormEvent,
  type KeyboardEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react"
import type { TokenUsage } from "../api/types.ts"
import { SpeechLevelMeter } from "../speech/SpeechLevelMeter.tsx"
import { joinSpokenText, useSpeechDictation } from "../speech/useSpeechDictation.ts"
import { SessionCost } from "./SessionCost.tsx"
import { ErrorMessage } from "./ErrorMessage.tsx"
import { HoverTooltip } from "./HoverTooltip.tsx"
import { MaterialIcon } from "./MaterialIcon.tsx"
import { Button } from "./Button.tsx"

type ReplyComposerProps = {
  // Identifies the open session. The reply box takes the focus again when it changes.
  sessionKey: string
  tokenUsage: TokenUsage
  isSending: boolean
  replyErrorMessage: string | null
  onSend: (message: string) => Promise<boolean>
}

function activeElementIsAnotherTextField(replyField: HTMLTextAreaElement): boolean {
  const activeElement = document.activeElement
  if (!(activeElement instanceof HTMLElement) || activeElement === replyField) {
    return false
  }
  return (
    activeElement instanceof HTMLInputElement ||
    activeElement instanceof HTMLTextAreaElement ||
    activeElement.isContentEditable
  )
}

export function ReplyComposer({ sessionKey, tokenUsage, isSending, replyErrorMessage, onSend }: ReplyComposerProps) {
  const replyFieldRef = useRef<HTMLTextAreaElement>(null)
  const [replyText, setReplyText] = useState("")
  const {
    isListening,
    isTranscribing,
    interimTranscript,
    errorMessage: speechErrorMessage,
    statusMessage,
    readLevel,
    toggleListening,
    stopListening,
  } = useSpeechDictation((spokenText) => {
    setReplyText((currentReply) => joinSpokenText(currentReply, spokenText))
  })
  const composedReply = joinSpokenText(replyText, interimTranscript)
  const trimmedReply = composedReply.trim()
  const canSend = trimmedReply.length > 0 && !isSending
  const microphoneLabel = isListening ? "Stop audio note" : "Audio note"

  useEffect(() => {
    if (isSending) {
      stopListening()
    }
  }, [isSending, stopListening])

  useLayoutEffect(() => {
    if (isSending) {
      return
    }
    const replyField = replyFieldRef.current
    if (!replyField || activeElementIsAnotherTextField(replyField)) {
      return
    }
    replyField.focus()
  }, [isSending, sessionKey])

  // Fits the reply box to its text: one line when empty, growing to the
  // three-line `max-height` set in the className, then scrolling.
  useEffect(() => {
    const replyField = replyFieldRef.current
    if (!replyField) {
      return
    }
    replyField.style.height = ""
    replyField.style.overflowY = "hidden"
    // An empty box keeps the one line from `rows={1}`. Measuring it would size
    // it to the placeholder, which wraps to two lines in a narrow drawer.
    const replyIsEmpty = composedReply === ""
    if (replyIsEmpty) {
      return
    }
    const maxReplyHeightPx = parseFloat(getComputedStyle(replyField).maxHeight)
    const contentHeightPx = replyField.scrollHeight
    replyField.style.height = `${Math.min(contentHeightPx, maxReplyHeightPx)}px`
    replyField.style.overflowY = contentHeightPx > maxReplyHeightPx ? "auto" : "hidden"
  }, [composedReply])

  async function sendReply() {
    if (!canSend) {
      return
    }
    const messageToSend = trimmedReply
    stopListening()
    setReplyText("")
    const didSend = await onSend(messageToSend)
    if (!didSend) {
      setReplyText(messageToSend)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void sendReply()
  }

  function handleReplyKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    const isEnter = event.key === "Enter"
    const isShiftHeld = event.shiftKey
    if (isEnter && !isShiftHeld) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  function handleReplyChange(event: ChangeEvent<HTMLTextAreaElement>) {
    stopListening()
    setReplyText(event.currentTarget.value)
  }

  return (
    <>
      {speechErrorMessage ? (
        <ErrorMessage message={speechErrorMessage} onRetry={isSending ? undefined : toggleListening} />
      ) : null}
      {replyErrorMessage ? (
        <ErrorMessage message={replyErrorMessage} onRetry={canSend ? () => void sendReply() : undefined} />
      ) : null}
      <form className="w-full" onSubmit={handleSubmit}>
        {statusMessage ? <p className="mb-2 px-3 text-body-md text-outline">{statusMessage}</p> : null}
        <div className="flex items-end gap-2 rounded-shape-lg bg-surface-container-low p-3 shadow-floating transition-all focus-within:ring-2 focus-within:ring-primary-container/40">
          <label className="sr-only" htmlFor="plan-reply">
            Message the assistant
          </label>
          <textarea
            ref={replyFieldRef}
            id="plan-reply"
            rows={1}
            disabled={isSending}
            placeholder="Message the assistant…"
            className="max-h-[calc(3lh+1rem)] w-full resize-none overflow-y-hidden border-0 bg-transparent px-1 py-2 text-body-lg leading-relaxed text-on-surface outline-none placeholder:text-outline"
            value={composedReply}
            onChange={handleReplyChange}
            onKeyDown={handleReplyKeyDown}
          />
          <div className="flex shrink-0 items-center gap-1 pb-1">
            <SpeechLevelMeter isListening={isListening} readLevel={readLevel} />
            <HoverTooltip label={isListening ? "Stop the audio note" : "Record an audio note"}>
              <Button
                type="button"
                aria-pressed={isListening}
                aria-label={microphoneLabel}
                disabled={isSending || isTranscribing}
                onClick={toggleListening}
                className={`cursor-pointer rounded-shape-md p-2 transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
                  isListening
                    ? "bg-primary-container/20 text-primary"
                    : "text-outline hover:bg-surface-container hover:text-on-surface"
                }`}
              >
                <MaterialIcon size="md" name={isListening ? "stop" : "mic"} />
              </Button>
            </HoverTooltip>
            <Button
              type="submit"
              disabled={!canSend}
              className="inline-flex h-control-md cursor-pointer items-center justify-center gap-2 rounded-shape-md bg-primary-container px-4 text-label-lg font-semibold text-on-primary-container shadow-raised transition-all hover:bg-secondary active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span>{isSending ? "Sending…" : "Send"}</span>
              <MaterialIcon size="md" name="arrow_upward" />
            </Button>
          </div>
        </div>
        <div className="flex items-center justify-between px-3 pt-2">
          <SessionCost tokenUsage={tokenUsage} />
          <span className="text-label-md text-outline">Return to send · Shift+Return for a new line</span>
        </div>
      </form>
    </>
  )
}
