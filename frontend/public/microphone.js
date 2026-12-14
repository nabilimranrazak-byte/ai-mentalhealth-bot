// Collect 20 ms mono frames without playing the microphone through the speakers.
class Microphone extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new Int16Array(320);
    this.offset = 0;
  }
  process(inputs) {
    const channel = inputs[0]?.[0];
    if (channel) {
      for (const sample of channel) {
        this.frame[this.offset++] = Math.max(
          -32768,
          Math.min(32767, sample * 32768),
        );
        if (this.offset === this.frame.length) {
          this.port.postMessage(this.frame);
          this.offset = 0;
        }
      }
    }
    return true;
  }
}
registerProcessor("boba-microphone", Microphone);
