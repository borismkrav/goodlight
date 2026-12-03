import type { CapturedAudio } from "./microphoneCapture.ts"

const whisperSampleRate = 16000
const minimumSpeechSeconds = 0.4
const silenceMeanSquare = 0.0001

type SpeechTranscript = {
  text: string
}

type Transcriber = (audioUrl: string) => Promise<SpeechTranscript | SpeechTranscript[]>

let transcriberPromise: Promise<Transcriber> | null = null

function resample(samples: Float32Array, sourceSampleRate: number, targetSampleRate: number): Float32Array {
  if (sourceSampleRate === targetSampleRate) {
    return samples
  }
  const sampleCount = Math.max(1, Math.round((samples.length * targetSampleRate) / sourceSampleRate))
  const resampled = new Float32Array(sampleCount)
  const lastSourceIndex = samples.length - 1
  for (let index = 0; index < sampleCount; index += 1) {
    const sourcePosition = (index * sourceSampleRate) / targetSampleRate
    const leftIndex = Math.min(Math.floor(sourcePosition), lastSourceIndex)
    const rightIndex = Math.min(leftIndex + 1, lastSourceIndex)
    const weight = sourcePosition - leftIndex
    resampled[index] = samples[leftIndex] * (1 - weight) + samples[rightIndex] * weight
  }
  return resampled
}

function meanSquare(samples: Float32Array): number {
  if (samples.length === 0) {
    return 0
  }
  const step = Math.max(1, Math.floor(samples.length / 8000))
  let sum = 0
  let count = 0
  for (let index = 0; index < samples.length; index += step) {
    const sample = samples[index]
    sum += sample * sample
    count += 1
  }
  return sum / count
}

export function capturedAudioHasSpeech(capturedAudio: CapturedAudio): boolean {
  const durationSeconds = capturedAudio.samples.length / capturedAudio.sampleRate
  if (durationSeconds < minimumSpeechSeconds) {
    return false
  }
  return meanSquare(capturedAudio.samples) >= silenceMeanSquare
}

function writeAscii(view: DataView, offset: number, text: string) {
  for (let index = 0; index < text.length; index += 1) {
    view.setUint8(offset + index, text.charCodeAt(index))
  }
}

function wavBlob(samples: Float32Array, sampleRate: number): Blob {
  const bytesPerSample = 2
  const dataLength = samples.length * bytesPerSample
  const buffer = new ArrayBuffer(44 + dataLength)
  const view = new DataView(buffer)
  writeAscii(view, 0, "RIFF")
  view.setUint32(4, 36 + dataLength, true)
  writeAscii(view, 8, "WAVE")
  writeAscii(view, 12, "fmt ")
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * bytesPerSample, true)
  view.setUint16(32, bytesPerSample, true)
  view.setUint16(34, 16, true)
  writeAscii(view, 36, "data")
  view.setUint32(40, dataLength, true)
  let offset = 44
  for (let index = 0; index < samples.length; index += 1) {
    const clamped = Math.max(-1, Math.min(1, samples[index] ?? 0))
    const pcmValue = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
    view.setInt16(offset, pcmValue, true)
    offset += bytesPerSample
  }
  return new Blob([buffer], { type: "audio/wav" })
}

function transcriptText(result: SpeechTranscript | SpeechTranscript[]): string {
  if (Array.isArray(result)) {
    return result
      .map((item) => item.text)
      .join(" ")
      .trim()
  }
  return result.text.trim()
}

async function loadTranscriber(): Promise<Transcriber> {
  if (!transcriberPromise) {
    transcriberPromise = import("@huggingface/transformers")
      .then(async ({ env, pipeline }) => {
        env.allowLocalModels = false
        const wasmBackend = env.backends.onnx.wasm
        if (wasmBackend) {
          wasmBackend.numThreads = 1
        }
        const transcriber = await pipeline("automatic-speech-recognition", "Xenova/whisper-tiny.en", {
          dtype: "q8",
        })
        return (audioUrl: string) => transcriber(audioUrl) as Promise<SpeechTranscript | SpeechTranscript[]>
      })
      .catch((error: unknown) => {
        transcriberPromise = null
        throw error
      })
  }
  return transcriberPromise
}

export async function transcribeCapturedAudio(capturedAudio: CapturedAudio): Promise<string> {
  const samples = resample(capturedAudio.samples, capturedAudio.sampleRate, whisperSampleRate)
  const blob = wavBlob(samples, whisperSampleRate)
  const audioUrl = URL.createObjectURL(blob)
  try {
    const transcriber = await loadTranscriber()
    const result = await transcriber(audioUrl)
    return transcriptText(result)
  } finally {
    URL.revokeObjectURL(audioUrl)
  }
}
