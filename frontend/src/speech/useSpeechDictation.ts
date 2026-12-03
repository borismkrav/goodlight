import { useCallback, useEffect, useRef, useState } from "react"
import { capturedAudioHasSpeech, transcribeCapturedAudio } from "./localSpeechTranscriber.ts"
import { type CapturedAudio, type MicrophoneCapture, startMicrophoneCapture } from "./microphoneCapture.ts"

type BrowserSpeechRecognition = {
  continuous: boolean
  interimResults: boolean
  lang: string
  start: () => void
  stop: () => void
  abort: () => void
  onresult: ((event: SpeechRecognitionEvent) => void) | null
  onerror: ((event: SpeechRecognitionErrorEvent) => void) | null
  onend: (() => void) | null
}

type BrowserSpeechRecognitionConstructor = new () => BrowserSpeechRecognition

export type SpeechDictation = {
  isListening: boolean
  isTranscribing: boolean
  interimTranscript: string
  errorMessage: string | null
  statusMessage: string | null
  readLevel: () => number
  toggleListening: () => void
  stopListening: () => void
}

function speechRecognitionConstructor(): BrowserSpeechRecognitionConstructor | null {
  const speechWindow = window as Window & {
    SpeechRecognition?: BrowserSpeechRecognitionConstructor
    webkitSpeechRecognition?: BrowserSpeechRecognitionConstructor
  }
  return speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition ?? null
}

// The sentence for a blocked microphone names where to unblock it, because "Allow
// microphone access" alone left a beginner without a next step.
const MICROPHONE_BLOCKED_MESSAGE =
  "The browser blocked the microphone. Click the icon at the left of the address bar, allow the microphone, and try again."
// Said after a recording in which nothing was heard, so an audio note that
// produced no text does not end in silence.
const NO_SPEECH_HEARD_MESSAGE = "No speech was heard. Speak a little closer to the microphone and try again."

function messageForSpeechError(errorCode: SpeechRecognitionErrorCode): string {
  switch (errorCode) {
    case "not-allowed":
    case "service-not-allowed":
      return MICROPHONE_BLOCKED_MESSAGE
    case "audio-capture":
      return "No microphone is available."
    case "network":
      return "This browser could not reach its speech service."
    case "language-not-supported":
      return "This browser cannot recognize speech in the current language."
    case "no-speech":
    case "aborted":
    case "phrases-not-supported":
      return "The microphone could not turn speech into text."
    default: {
      const unexpectedErrorCode: never = errorCode
      return unexpectedErrorCode
    }
  }
}

function vendorSpeechCannotContinue(errorCode: SpeechRecognitionErrorCode): boolean {
  return errorCode === "network" || errorCode === "language-not-supported" || errorCode === "service-not-allowed"
}

export function joinSpokenText(existingText: string, spokenText: string): string {
  const trimmedSpokenText = spokenText.trim()
  if (trimmedSpokenText.length === 0) {
    return existingText
  }
  if (existingText.length === 0) {
    return trimmedSpokenText
  }
  const lastCharacter = existingText.at(-1) ?? ""
  const needsSpace = lastCharacter !== " " && lastCharacter !== "\n"
  if (needsSpace) {
    return `${existingText} ${trimmedSpokenText}`
  }
  return `${existingText}${trimmedSpokenText}`
}

export function useSpeechDictation(onFinalTranscript: (spokenText: string) => void): SpeechDictation {
  const onFinalTranscriptRef = useRef(onFinalTranscript)
  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null)
  const captureRef = useRef<MicrophoneCapture | null>(null)
  const shouldRestartRef = useRef(false)
  const isListeningRef = useRef(false)
  const vendorSpeechFailedRef = useRef(false)
  const receivedVendorTranscriptRef = useRef(false)
  const isMountedRef = useRef(true)
  const [isListening, setIsListening] = useState(false)
  const [isTranscribing, setIsTranscribing] = useState(false)
  const [interimTranscript, setInterimTranscript] = useState("")
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    onFinalTranscriptRef.current = onFinalTranscript
  }, [onFinalTranscript])

  useEffect(() => {
    isMountedRef.current = true
    return () => {
      isMountedRef.current = false
    }
  }, [])

  useEffect(() => {
    const Recognition = speechRecognitionConstructor()
    if (!Recognition) {
      return
    }
    const recognition = new Recognition()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = navigator.language || "en-US"
    recognition.onresult = (event) => {
      let finalizedSpokenText = ""
      let interimSpokenText = ""
      for (let resultIndex = event.resultIndex; resultIndex < event.results.length; resultIndex += 1) {
        const recognitionResult = event.results[resultIndex]
        const transcript = recognitionResult[0]?.transcript ?? ""
        if (recognitionResult.isFinal) {
          finalizedSpokenText += transcript
        } else {
          interimSpokenText += transcript
        }
      }
      if (finalizedSpokenText.trim().length > 0 || interimSpokenText.trim().length > 0) {
        receivedVendorTranscriptRef.current = true
        vendorSpeechFailedRef.current = false
        setStatusMessage(null)
      }
      if (finalizedSpokenText.trim().length > 0) {
        onFinalTranscriptRef.current(finalizedSpokenText)
      }
      setInterimTranscript(interimSpokenText)
    }
    recognition.onerror = (event) => {
      if (event.error === "no-speech" || event.error === "aborted") {
        return
      }
      if (vendorSpeechCannotContinue(event.error) && captureRef.current) {
        vendorSpeechFailedRef.current = true
        shouldRestartRef.current = false
        setErrorMessage(null)
        setStatusMessage("Listening…")
        return
      }
      shouldRestartRef.current = false
      setErrorMessage(messageForSpeechError(event.error))
    }
    recognition.onend = () => {
      if (shouldRestartRef.current) {
        setInterimTranscript("")
        try {
          recognition.start()
          return
        } catch {
          shouldRestartRef.current = false
        }
      }
      if (captureRef.current && vendorSpeechFailedRef.current) {
        return
      }
      isListeningRef.current = false
      setIsListening(false)
      setInterimTranscript("")
    }
    recognitionRef.current = recognition
    return () => {
      shouldRestartRef.current = false
      isListeningRef.current = false
      recognition.onresult = null
      recognition.onerror = null
      recognition.onend = null
      recognition.abort()
      recognitionRef.current = null
      captureRef.current?.discard()
      captureRef.current = null
    }
  }, [])

  const transcribeCapture = useCallback((capturedAudio: CapturedAudio) => {
    if (!capturedAudioHasSpeech(capturedAudio)) {
      setErrorMessage(NO_SPEECH_HEARD_MESSAGE)
      setStatusMessage(null)
      return
    }
    setIsTranscribing(true)
    setStatusMessage("Turning speech into text…")
    void transcribeCapturedAudio(capturedAudio)
      .then((spokenText) => {
        if (!isMountedRef.current) {
          return
        }
        if (spokenText.length === 0) {
          setErrorMessage(NO_SPEECH_HEARD_MESSAGE)
          return
        }
        onFinalTranscriptRef.current(spokenText)
      })
      .catch(() => {
        if (!isMountedRef.current) {
          return
        }
        setErrorMessage("The recording could not be turned into text.")
      })
      .finally(() => {
        if (!isMountedRef.current) {
          return
        }
        setIsTranscribing(false)
        setStatusMessage(null)
      })
  }, [])

  const stopListening = useCallback(() => {
    shouldRestartRef.current = false
    const wasListening = isListeningRef.current
    const vendorSpeechFailed = vendorSpeechFailedRef.current
    const receivedVendorTranscript = receivedVendorTranscriptRef.current
    const capture = captureRef.current
    captureRef.current = null
    isListeningRef.current = false
    vendorSpeechFailedRef.current = false
    receivedVendorTranscriptRef.current = false
    setIsListening(false)
    setInterimTranscript("")
    setStatusMessage(null)
    if (wasListening) {
      try {
        recognitionRef.current?.stop()
      } catch {
        setErrorMessage("The microphone could not be stopped.")
      }
    }
    if (!capture) {
      return
    }
    if (!vendorSpeechFailed || receivedVendorTranscript) {
      capture.discard()
      if (!receivedVendorTranscript) {
        setErrorMessage(NO_SPEECH_HEARD_MESSAGE)
      }
      return
    }
    transcribeCapture(capture.stop())
  }, [transcribeCapture])

  const toggleListening = useCallback(() => {
    if (isListeningRef.current) {
      stopListening()
      return
    }
    setErrorMessage(null)
    setStatusMessage(null)
    receivedVendorTranscriptRef.current = false
    vendorSpeechFailedRef.current = false
    void startMicrophoneCapture()
      .then((capture) => {
        if (!isMountedRef.current) {
          capture.discard()
          return
        }
        captureRef.current = capture
        const recognition = recognitionRef.current
        if (!recognition) {
          vendorSpeechFailedRef.current = true
          isListeningRef.current = true
          setIsListening(true)
          setStatusMessage("Listening…")
          return
        }
        shouldRestartRef.current = true
        isListeningRef.current = true
        setIsListening(true)
        try {
          recognition.start()
        } catch {
          shouldRestartRef.current = false
          vendorSpeechFailedRef.current = true
          setStatusMessage("Listening…")
        }
      })
      .catch(() => {
        if (!isMountedRef.current) {
          return
        }
        setErrorMessage(MICROPHONE_BLOCKED_MESSAGE)
      })
  }, [stopListening])

  const readLevel = useCallback(() => captureRef.current?.readLevel() ?? 0, [])

  return {
    isListening,
    isTranscribing,
    interimTranscript,
    errorMessage,
    statusMessage,
    readLevel,
    toggleListening,
    stopListening,
  }
}
