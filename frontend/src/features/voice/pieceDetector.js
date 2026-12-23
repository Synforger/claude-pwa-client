// The detection of speech on pieces of sound that come from outside (the microphone of the iPhone app), with the same
// shape as MicVAD of @ricky0123/vad-web: `start`, `pause`, `destroy` and its callbacks. MicVAD itself needs an
// AudioContext and a MediaStream, so its two inner parts are used directly: the FrameProcessor and the Silero model.

// deep paths: the root of the package does not give the model or the default options
import { defaultModelFetcher } from '@ricky0123/vad-web/dist/default-model-fetcher'
import { FrameProcessor, defaultFrameProcessorOptions } from '@ricky0123/vad-web/dist/frame-processor'
import { Message } from '@ricky0123/vad-web/dist/messages'
import { Silero } from '@ricky0123/vad-web/dist/models'

const MODEL_FILE = 'silero_vad_v5.onnx'
// a piece is 512 samples at 16 kHz
const PIECE_MS = 32

//   ort            onnxruntime-web
//   base           where the model file is
//   pieces(listener) -> unsubscribe    the pieces of sound, as Float32Array
//   onError(error) the model failed on a piece
// The rest are the options and callbacks of MicVAD.
export async function createPieceDetector({
  ort, base, pieces, onError, onSpeechStart, onFrameProcessed, onSpeechRealStart, onSpeechEnd, onVADMisfire,
  ...options
}) {
  // read as MicVAD reads it
  const model = await Silero.new(ort, () => defaultModelFetcher(base + MODEL_FILE))
  // without the defaults there is no threshold, and no speech is ever found
  const processor = new FrameProcessor(
    model.process, model.reset_state, { ...defaultFrameProcessorOptions, ...options }, PIECE_MS,
  )
  const handle = (event) => {
    if (event.msg === Message.FrameProcessed) onFrameProcessed?.(event.probs, event.frame)
    else if (event.msg === Message.SpeechStart) onSpeechStart?.()
    else if (event.msg === Message.SpeechRealStart) onSpeechRealStart?.()
    else if (event.msg === Message.SpeechEnd) onSpeechEnd?.(event.audio)
    else if (event.msg === Message.VADMisfire) onVADMisfire?.()
  }
  // one after the other: the model carries its state from each piece to the next
  let queue = Promise.resolve()
  const inOrder = (task) => {
    queue = queue.then(task).catch((error) => onError?.(error))
    return queue
  }
  const unsubscribe = pieces((piece) => inOrder(() => processor.process(piece, handle)))
  return {
    start: () => inOrder(() => processor.resume()),
    // speech that is going on is cut here and given to onSpeechEnd (`submitUserSpeechOnPause`)
    pause: () => inOrder(() => processor.pause(handle)),
    async destroy() {
      unsubscribe()
      await inOrder(() => {})
      await model.release()
    },
  }
}
