# Jarvis Live Watch & Learn — implementation spec

## Goal
A consent-based Android screen-sharing session where the user can open Instagram, scroll Reels, talk naturally with Jarvis, and optionally approve a visual moment as a reusable creative reference.

This is a native Android capability. The existing mobile web/PWA cannot reliably capture another Android app's screen in the background.

## Low-resource operating targets
- Capture through Android MediaProjection only after the Android system consent dialog.
- Capture at 1 frame/second (Gemini Live's supported video cadence); never run a continuous 30/60 FPS video pipeline.
- Downscale before JPEG encoding: default long edge 512 px, hard cap 768 px; JPEG quality 50–60.
- Use ImageReader with maxImages=2 and acquireLatestImage(); close every Image immediately.
- Keep at most one frame in flight. Drop stale frames when network/model processing is behind; never queue an unbounded backlog.
- Avoid storing a recording. Frames are transient and discarded after sending unless the user explicitly approves saving a reference.
- Audio: microphone is mono 16 kHz PCM in short bounded chunks. Optional Reel-audio capture is OFF by default; only after the user checks the opt-in does the service request Android playback capture filtered to Instagram's app UID and media usage. If Instagram or Android blocks capture, fall back to microphone-only. Mix the two streams into one bounded PCM path.
- Do not run local ML, OCR, face recognition, video encoding, or background polling on the phone.
- Stop projection, microphone, audio output, WebSocket and foreground notification immediately when the user taps Stop or Android revokes projection.

## Android lifecycle and privacy
- Use MediaProjection consent for every new session. Android's own system UI must identify what is shared.
- Run a foreground service with the mediaProjection type and visible persistent notification while capturing.
- Request microphone permission separately. Never silently capture system audio.
- Respect Android's projection stop callback. The initial capture uses current display metrics; orientation changes and app-window resize edge cases remain part of real-device validation.
- No automatic start on boot, no hidden capture, and no capture while the user has not started a session.
- Keep an obvious in-app Stop control and Android notification Stop action.

## Realtime transport
- Reuse the authenticated one-time /api/jarvis/voice-ticket flow; never put the Gemini API key in the APK.
- Reuse /api/jarvis/live?ticket=... as the server-side Gemini WebSocket proxy.
- Send the Gemini Live setup message, then multiplex realtimeInput.audio with 16 kHz PCM and realtimeInput.video with JPEG frames at 1 FPS.
- Receive audio/text from Gemini Live and route playback/transcripts to the Jarvis UI.
- The native client must not log tickets, audio, image payloads, cookies, or secrets.

## Memory consent
- Jarvis can suggest: That transition was sick — want me to remember this style?
- A visual memory is persisted only after the user explicitly chooses Learn this.
- No thanks discards the candidate frame and associated analysis.
- Saved memory should contain a small approved still frame plus a concise style description and user-provided note, not the full Reel or a screen recording.
- User can review and delete saved visual memories.

## Build and verification gates
1. Native APK builds in GitHub Actions on the test branch.
2. Verify screen-share permission, notification, frame sampling and immediate stop on a real Android device.
3. Measure memory, CPU, battery and thermal behaviour during a 20-minute scroll session.
4. Verify network backpressure drops frames instead of accumulating memory.
5. Verify Jarvis can react conversationally and only saves a reference after approval.
6. Do not call the feature live until the above device checks pass.

## Current limitations
The current app is a web/PWA hosted on Render. It has Gemini Live audio but no Android MediaProjection client. A browser-only implementation must not be presented as reliable cross-app screen sharing on Android.