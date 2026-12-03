export type CapturedAudio = {
  samples: Float32Array
  sampleRate: number
}

export type MicrophoneCapture = {
  stop: () => CapturedAudio
  discard: () => void
  readLevel: () => number
}

function concatSamples(chunks: Float32Array[]): Float32Array {
  const totalLength = chunks.reduce((total, chunk) => total + chunk.length, 0)
  const samples = new Float32Array(totalLength)
  let offset = 0
  for (const chunk of chunks) {
    samples.set(chunk, offset)
    offset += chunk.length
  }
  return samples
}

export async function startMicrophoneCapture(): Promise<MicrophoneCapture> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const audioContext = new AudioContext()
  if (audioContext.state === "suspended") {
    await audioContext.resume()
  }
  const source = audioContext.createMediaStreamSource(stream)
  const analyser = audioContext.createAnalyser()
  analyser.fftSize = 1024
  const timeDomain = new Uint8Array(analyser.fftSize)
  const processor = audioContext.createScriptProcessor(4096, 1, 1)
  const chunks: Float32Array[] = []
  processor.onaudioprocess = (event) => {
    const channelSamples = event.inputBuffer.getChannelData(0)
    chunks.push(new Float32Array(channelSamples))
  }
  const silentGain = audioContext.createGain()
  silentGain.gain.value = 0
  source.connect(analyser)
  analyser.connect(processor)
  processor.connect(silentGain)
  silentGain.connect(audioContext.destination)

  let isClosed = false

  function closeCapture() {
    if (isClosed) {
      return
    }
    isClosed = true
    processor.onaudioprocess = null
    source.disconnect()
    analyser.disconnect()
    processor.disconnect()
    silentGain.disconnect()
    for (const track of stream.getTracks()) {
      track.stop()
    }
    void audioContext.close()
  }

  return {
    stop: () => {
      const capturedAudio = {
        samples: concatSamples(chunks),
        sampleRate: audioContext.sampleRate,
      }
      closeCapture()
      return capturedAudio
    },
    discard: () => {
      closeCapture()
    },
    readLevel: () => {
      analyser.getByteTimeDomainData(timeDomain)
      let sumOfSquares = 0
      for (const sampleByte of timeDomain) {
        const centeredSample = (sampleByte - 128) / 128
        sumOfSquares += centeredSample * centeredSample
      }
      const rootMeanSquare = Math.sqrt(sumOfSquares / timeDomain.length)
      return Math.min(1, rootMeanSquare * 4)
    },
  }
}
