# OCTOM-AI Sequence JSON Schema Reference

A sequence is a JSON array of node objects (or `{"sequence": [...], "targets": [...]}`), ordered by ascending integer `order` starting from `1`.

## 1. Input Nodes

### `mouse_event`
```json
{
  "type": "mouse_event",
  "order": 1,
  "time": 150,
  "x": 640,
  "y": 420,
  "mouseButton": 513,
  "scrollDelta": 0,
  "mstate": "down"
}
```
- `mstate`: `"move" | "down" | "up" | "scroll_up" | "scroll_down"`
- `mouseButton`:
  - `0` — move / scroll
  - `513` — Left Down (`WM_LBUTTONDOWN`), `514` — Left Up (`WM_LBUTTONUP`)
  - `516` — Right Down (`WM_RBUTTONDOWN`), `517` — Right Up (`WM_RBUTTONUP`)
  - `519` — Middle Down (`WM_MBUTTONDOWN`), `520` — Middle Up (`WM_MBUTTONUP`)
- `scrollDelta`: multiples of `±120` for scroll events, else `0`.
- `time`: milliseconds pause **after** this event.
- **Optional `anchor` (Phase 4+ Resolution-Independent Anchor-Relative Coordinates):**
  ```json
  "anchor": {
    "ref": "locate:SignInButton",
    "origin": "center",
    "dx": 0,
    "dy": 42,
    "normalized": false,
    "authorDpiScale": 1.0
  }
  ```
  - `ref`: `"locate:<label>" | "window:active" | "window:<title>" | "screen_percent"`
  - `origin`: `"top_left" | "center" | "bottom_right"`

### `keyboard_event`
```json
{
  "type": "keyboard_event",
  "order": 3,
  "time": 40,
  "keyCode": 13,
  "kstate": "keydown"
}
```
- `kstate`: `"keydown" | "keyup"` (ALWAYS pair!)
- Common Windows Virtual-Key (`keyCode`) values:
  - `8` Backspace, `9` Tab, `13` Enter, `16` Shift, `17` Ctrl, `18` Alt, `27` Esc, `32` Space
  - `37..40` Left/Up/Right/Down arrows, `46` Delete
  - `48..57` `0..9`, `65..90` `A..Z`, `112..123` `F1..F12`, `91` Left Win

### `type_text`
```json
{
  "type": "type_text",
  "order": 4,
  "label": "Enter username",
  "value": "$(secret:AppUsername)"
}
```
- Literal ASCII text or server-side placeholders: `$(secret:Name)`, `$(clientIp)`, `$(machineName)`.

## 2. Visual Verification & Locate Gates

### `locate` (fires BEFORE the anchored `mouse_event`)
```json
{
  "type": "locate",
  "order": 1,
  "label": "SignInButton",
  "ocrText": "Sign In",
  "backend": "ocr",
  "onFail": "pause",
  "settleMs": 500,
  "timeoutMs": 10000,
  "retryCount": 2,
  "retryDelayMs": 800
}
```
- `backend`: `"ocr" | "template" | "template_then_ocr"` (plus `"uia" | "uia_then_ocr" | "uia_then_template_then_ocr"` in Phase 6+)
- `onFail`: `"fallback" | "pause" | "abort" | "skip" | "goto"`

### `verify` (fires AFTER the anchored event)
```json
{
  "type": "verify",
  "order": 2,
  "label": "Dashboard loaded",
  "ocrCondition": "Welcome",
  "prompt": "Confirm the main dashboard is open without error popups.",
  "matchMode": "contains",
  "backend": "ocr_then_vlm",
  "onFail": "pause",
  "settleMs": 1000,
  "timeoutMs": 20000,
  "retryCount": 1,
  "retryDelayMs": 1000
}
```
- `matchMode`: `"contains" | "exact" | "regex"`
- `backend`: `"ocr" | "vlm" | "ocr_then_vlm"`
- `onFail`: `"pause" | "abort" | "skip" | "goto"`

## 3. Flow Control & Adaptive Nodes

- `section`: `{"type": "section", "order": 1, "label": "RetryLogin"}`
- `loop_end`: `{"type": "loop_end", "order": 10, "label": "RetryLogin", "iterations": 3}`
- `local_check`: `{"type": "local_check", "order": 5, "label": "Notepad open", "kind": "window|file|process|registry", "target": "Notepad", "matchMode": "contains", "expects": true, "onFail": "pause"}`
- `wait_settled` *(Phase 4+)*: `{"type": "wait_settled", "order": 6, "label": "Wait paint", "minWaitMs": 150, "maxWaitMs": 8000, "quietWindowMs": 400, "onTimeout": "continue"}`
- `barrier` *(Phase 5+)*: `{"type": "barrier", "order": 8, "label": "AllLoggedIn", "quorumPercent": 100, "timeoutMs": 30000, "onTimeout": "abort"}`
