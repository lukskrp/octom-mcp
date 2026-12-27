# Tier-3 Intervention Playbook

When a `verify` or `locate` checkpoint fails after Tier-1 (Tesseract OCR) and Tier-2 (Laya Neural Router), OCTOM-AI pauses only the affected client (leaving the rest of the fleet running) and creates an **Intervention**.

## Step 1: Inspect Context
Call `octom_list_interventions()` and examine:
1. `screenshotPath` (load with your vision tool or `octom_screenshot(clientIp)`).
2. `clientSpec.timingProfile` (`delayMultiplier`, `verifySettleMs`, `desyncCount`).
3. `layaRecommendation` (`choice`: `continue | abort | needs_vision`, `recommendedSettleMs`).
4. `ocrCondition` vs `observedDetail`.

## Step 2: Decide Action

| Visual Diagnosis | Action |
|---|---|
| **Spinner / blank window / app still loading** (slow CPU/RAM) | Resolve `decision="continue"` with `adjust_verify_settle_ms` increased (e.g., Laya's `recommendedSettleMs` or `current * 1.8`, capped at 10000ms) so future runs self-heal. |
| **Expected state IS visible** (minor OCR typo / font scaling) | Resolve `decision="continue"` (no abort needed); consider relaxing `ocrCondition` to a shorter unique substring. |
| **Unexpected modal / UAC / wrong screen** | Resolve `decision="abort"` on this client so subsequent blind clicks do not misfire; inspect or author a recovery sequence. |
| **Critical destructive step ahead & screen uncertain** | Always fail-closed: `decision="abort"`. |

## Step 3: Verify Fleet Recovery
After resolving all interventions, call `octom_run_status(run_id)` to confirm 100% completion or clean aborts.
