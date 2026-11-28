// The phone line in the browser, shared by /prova, /telefon and /consola.
//
// Microphone → AudioWorklet → 8 kHz → G.711 μ-law (Sun's algorithm, as Python's audioop and Twilio) in 20 ms
// frames → /ws with the Twilio Media Streams protocol (connected, start, media, dtmf, stop). What comes back
// ("media", "clear") is decoded and scheduled on the same AudioContext.
//
// The AudioContext must be created inside a user gesture (Safari only plays audio from such a context), so the
// pages create it in their click handler and pass it in.
"use strict";

// ---------------------------------------------------------------- G.711 μ-law
const SEG_END = [0x3f, 0x7f, 0xff, 0x1ff, 0x3ff, 0x7ff, 0xfff, 0x1fff];
export function linToUlaw(pcm) {  // 16-bit sample → μ-law byte (14-bit, segment search)
  pcm >>= 2;
  let mask = 0xff;
  if (pcm < 0) { pcm = -pcm; mask = 0x7f; }
  if (pcm > 8159) pcm = 8159;
  pcm += 0x21;
  let seg = 0;
  while (seg < 8 && pcm > SEG_END[seg]) seg++;
  if (seg >= 8) return 0x7f ^ mask;
  return ((seg << 4) | ((pcm >> (seg + 1)) & 0xf)) ^ mask;
}
export function ulawToLin(u) {
  u = ~u & 0xff;
  const sign = u & 0x80, exp = (u >> 4) & 7, mant = u & 0x0f;
  const s = (((mant << 3) + 0x84) << exp) - 0x84;
  return sign ? -s : s;
}
export const ULAW_SILENCE = 0xff;
export const b64 = (bytes) => { let s = ""; for (const b of bytes) s += String.fromCharCode(b); return btoa(s); };
export const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

/** The directory of the current page ("/" for /prova, /telefon or /consola): the server's routes hang from it. */
export const base = () => location.pathname.replace(/[^/]*$/, "");
export const wsUrl = (path) => `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}${base()}${path}`;

// ---------------------------------------------------------------- capture
const WORKLET = `class Cap extends AudioWorkletProcessor { process(i) { if (i[0][0]) this.port.postMessage(i[0][0].slice(0)); return true; } }
                 registerProcessor("cap", Cap);`;

/** Microphone → 20 ms μ-law frames. onFrame(Uint8Array(160)), onLevel(peak 0..1). Returns {stop()}. */
export async function capture(ctx, stream, onFrame, onLevel) {
  if (!ctx.__capLoaded) {
    await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], { type: "application/javascript" })));
    ctx.__capLoaded = true;
  }
  const node = new AudioWorkletNode(ctx, "cap");
  const source = ctx.createMediaStreamSource(stream);
  source.connect(node);
  let pending = new Float32Array(0), phase = 0, frame = new Uint8Array(160), n = 0;
  const ratio = ctx.sampleRate / 8000;
  node.port.onmessage = (e) => {
    const x = e.data;
    let peak = 0;
    for (const v of x) peak = Math.max(peak, Math.abs(v));
    if (onLevel) onLevel(peak);
    // box filter over each output sample's span, then decimate: enough for a telephone band
    const joined = new Float32Array(pending.length + x.length);
    joined.set(pending); joined.set(x, pending.length);
    let pos = phase;
    while (pos + ratio <= joined.length) {
      let acc = 0, k = 0;
      for (let i = Math.floor(pos); i < Math.floor(pos + ratio); i++) { acc += joined[i]; k++; }
      const s = k ? acc / k : 0;
      frame[n++] = linToUlaw(Math.max(-32768, Math.min(32767, Math.round(s * 32767))));
      if (n === 160) { onFrame(frame); frame = new Uint8Array(160); n = 0; }  // 20 ms, as Twilio sends it
      pos += ratio;
    }
    const keep = Math.floor(pos);
    pending = joined.slice(keep); phase = pos - keep;
  };
  return {
    stop() { node.port.onmessage = null; try { source.disconnect(); node.disconnect(); } catch (e) {} },
  };
}

/** Opens the microphone for a call (echo cancellation: the phone's speaker must not reach the line). */
export function openMic() {
  return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
}

// ---------------------------------------------------------------- playback
/** μ-law 8 kHz chunks played back to back on one timeline; clear() drops what is queued. */
export class Player {
  constructor(ctx, { lead = 0.05, maxAhead = 0, dest = null } = {}) {
    this.ctx = ctx; this.lead = lead; this.maxAhead = maxAhead; this.dest = dest || ctx.destination;
    this.at = 0; this.playing = new Set(); this.native8k = true;
  }
  _buffer(u) {
    if (this.native8k) {
      try {
        const buf = this.ctx.createBuffer(1, u.length, 8000);
        const ch = buf.getChannelData(0);
        for (let i = 0; i < u.length; i++) ch[i] = ulawToLin(u[i]) / 32768;
        return buf;
      } catch (e) { this.native8k = false; }  // an engine without 8 kHz buffers: upsample here
    }
    const r = this.ctx.sampleRate / 8000, n = Math.floor(u.length * r);
    const buf = this.ctx.createBuffer(1, n, this.ctx.sampleRate), ch = buf.getChannelData(0);
    for (let i = 0; i < n; i++) {
      const p = i / r, j = Math.floor(p), f = p - j;
      const a = ulawToLin(u[j]) / 32768, b = j + 1 < u.length ? ulawToLin(u[j + 1]) / 32768 : a;
      ch[i] = a + (b - a) * f;
    }
    return buf;
  }
  push(u) {
    const ctx = this.ctx;
    if (!ctx || ctx.state === "closed" || !u.length) return;
    const buf = this._buffer(u);
    const src = ctx.createBufferSource();
    src.buffer = buf; src.connect(this.dest);
    const now = ctx.currentTime;
    if (this.at < now + 0.005) this.at = now + this.lead;          // underrun: start again with some lead
    else if (this.maxAhead && this.at > now + this.maxAhead) this.at = now + this.lead;  // drifted: catch up
    src.start(this.at); this.at += buf.duration;
    this.playing.add(src);
    src.onended = () => this.playing.delete(src);
  }
  clear() {
    for (const s of this.playing) { try { s.stop(); } catch (e) {} }
    this.playing.clear(); this.at = 0;
  }
  get busy() { return this.ctx && this.at > this.ctx.currentTime; }
}

// ---------------------------------------------------------------- tones
const DTMF = { "1": [697, 1209], "2": [697, 1336], "3": [697, 1477], "4": [770, 1209], "5": [770, 1336], "6": [770, 1477],
  "7": [852, 1209], "8": [852, 1336], "9": [852, 1477], "*": [941, 1209], "0": [941, 1336], "#": [941, 1477] };

/** A short key tone (dual tone, as a phone keypad), or a European ringback beep (425 Hz) with tone(ctx, null, s). */
export function tone(ctx, key, seconds = 0.12, volume = 0.08) {
  if (!ctx || ctx.state === "closed") return;
  const freqs = key ? DTMF[key] : [425];
  if (!freqs) return;
  const t = ctx.currentTime + 0.01, g = ctx.createGain();
  g.gain.setValueAtTime(0, t);
  g.gain.linearRampToValueAtTime(volume, t + 0.01);
  g.gain.setValueAtTime(volume, t + seconds - 0.02);
  g.gain.linearRampToValueAtTime(0, t + seconds);
  g.connect(ctx.destination);
  for (const f of freqs) {
    const o = ctx.createOscillator();
    o.frequency.value = f; o.connect(g); o.start(t); o.stop(t + seconds + 0.02);
  }
}

// ---------------------------------------------------------------- the call
/**
 * One call on /ws, as Twilio would place it.
 *   const call = new PhoneLine({ onStatus, onOpen, onClose, onEvent, onLevel, events: true });
 *   await call.start(ctx);   // ctx created in the click
 * onStatus("mic" | "mic-slow" | "connecting"), onOpen(), onClose({ code, failed, why }), onEvent(ev) (with events: true,
 * the call log from /prova/events), onLevel(peak).
 */
export class PhoneLine {
  constructor(handlers = {}) {
    this.h = handlers;
    this.sid = "MZ" + crypto.randomUUID().replace(/-/g, "");
    this.callSid = "CAprova" + crypto.randomUUID().replace(/-/g, "").slice(0, 25);
    this.ws = null; this.ctx = null; this.stream = null; this.cap = null; this.events = null; this.player = null;
    this.muted = false; this.closed = false; this.opened = false;
  }
  _emit(name, ...a) { if (this.h[name]) this.h[name](...a); }

  /** Microphone first (its permission prompt), then the line. */
  async start(ctx) {
    this.ctx = ctx;
    this.player = new Player(ctx);
    this._emit("onStatus", "mic");
    const slow = setTimeout(() => this._emit("onStatus", "mic-slow"), 4000);
    try { this.stream = await openMic(); } finally { clearTimeout(slow); }
    if (this.closed) { this.stream.getTracks().forEach((t) => t.stop()); return; }
    this.cap = await capture(ctx, this.stream, (frame) => this._send(frame), (peak) => this._emit("onLevel", this.muted ? 0 : peak));
  }

  /** Opens the websocket (after start(); /telefon waits for the ringback first). */
  connect() {
    if (this.closed) return;
    this._emit("onStatus", "connecting");
    if (this.h.events) {
      this.events = new EventSource(`${base()}prova/events/${this.callSid}`);
      this.events.onmessage = (e) => this._emit("onEvent", JSON.parse(e.data));
    }
    const ws = this.ws = new WebSocket(wsUrl("ws"));
    const timer = setTimeout(() => { if (ws.readyState !== 1) this.close({ failed: true, why: "timeout" }); }, 8000);
    ws.onopen = () => {
      clearTimeout(timer);
      ws.send(JSON.stringify({ event: "connected", protocol: "Call", version: "1.0.0" }));
      ws.send(JSON.stringify({ event: "start", sequenceNumber: "1", streamSid: this.sid,
        start: { streamSid: this.sid, callSid: this.callSid, accountSid: "ACprova", tracks: ["inbound"], customParameters: {},
                 mediaFormat: { encoding: "audio/x-mulaw", sampleRate: 8000, channels: 1 } } }));
      this.opened = true;
      this._emit("onOpen");
    };
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.event === "media") this.player.push(unb64(m.media.payload));
      else if (m.event === "clear") this.player.clear();
    };
    // 1000/1005 is the server ending the call; anything else (1006: the network) is a dropped call
    ws.onclose = (e) => this.close({ code: e.code, failed: !(e.code === 1000 || e.code === 1005), why: "closed", remote: true });
    ws.onerror = () => this.close({ failed: true, why: "error", remote: true });
  }

  _send(frame) {
    const ws = this.ws;
    if (!ws || ws.readyState !== 1) return;
    if (this.muted) frame = new Uint8Array(160).fill(ULAW_SILENCE);  // the line stays open, with silence
    ws.send(JSON.stringify({ event: "media", streamSid: this.sid, media: { payload: b64(frame) } }));
  }

  setMuted(on) {
    this.muted = !!on;
    if (this.stream) for (const t of this.stream.getAudioTracks()) t.enabled = !on;
  }

  digit(k) {
    const ws = this.ws;
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ event: "dtmf", streamSid: this.sid, dtmf: { track: "inbound_track", digit: k } }));
  }

  /** Hang up (or the line dropped). Closes the old call's feed and audio a bit later (last events, last audio). */
  close(info = {}) {
    if (this.closed) return;
    this.closed = true;
    const ws = this.ws;
    if (ws) {
      ws.onclose = ws.onerror = ws.onmessage = null;
      if (ws.readyState === 1) { ws.send(JSON.stringify({ event: "stop", streamSid: this.sid, stop: {} })); ws.close(); }
      else if (ws.readyState === 0) ws.close();
    }
    const events = this.events;
    if (events) setTimeout(() => events.close(), 3000);
    if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
    if (this.cap) this.cap.stop();
    if (this.player && !info.remote) this.player.clear();
    this._emit("onClose", { opened: this.opened, ...info });
  }
}
