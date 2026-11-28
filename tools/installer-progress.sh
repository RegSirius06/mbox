#!/usr/bin/env bash
# Shared progress reporting for MBox production and experimental installers.
# Progress is by completed *steps*, never an invented compiler percentage.
# Call installer_begin only after non-destructive validation/confirmation.

installer_begin() {
  local operation=$1 total=$2
  [[ "$operation" =~ ^[a-zA-Z0-9-]+$ ]] || { echo 'Invalid installer log label' >&2; return 2; }
  ((total > 0 && total <= 99)) || return 2
  INSTALLER_TOTAL=$total
  INSTALLER_STEP=0
  INSTALLER_LABEL=$operation
  INSTALLER_STARTED=$SECONDS
  INSTALLER_STAGE='preparing'
  # Logs can contain hostnames and configuration details: root-only directory.
  INSTALLER_LOG_DIR=${MBOX_INSTALL_LOG_DIR:-/var/log/mbox-installer}
  install -d -m 0700 "$INSTALLER_LOG_DIR"
  INSTALLER_LOG=$(mktemp "$INSTALLER_LOG_DIR/${operation}.XXXXXXXX.log")
  chmod 0600 "$INSTALLER_LOG"
  # Log all ordinary command output without delaying its appearance on screen.
  exec > >(tee -a "$INSTALLER_LOG") 2>&1
  set -E
  trap 'installer_failed "$?"' ERR
  printf '\n[  0%%] Starting %s (%s steps)\n' "$operation" "$INSTALLER_TOTAL"
  printf 'Full installation log: %s\n' "$INSTALLER_LOG"
}

installer_step() {
  INSTALLER_STEP=$((INSTALLER_STEP + 1))
  INSTALLER_STAGE=$1
  if ((INSTALLER_STEP > INSTALLER_TOTAL)); then
    echo 'INTERNAL ERROR: installer step count exceeded' >&2
    return 2
  fi
  printf '\n[%3d%%] [%02d/%02d] %s\n' \
    "$((100 * (INSTALLER_STEP - 1) / INSTALLER_TOTAL))" \
    "$INSTALLER_STEP" "$INSTALLER_TOTAL" "$INSTALLER_STAGE"
}

installer_ok() {
  printf '[%3d%%] [%02d/%02d] OK · %s (elapsed %ss)\n' \
    "$((100 * INSTALLER_STEP / INSTALLER_TOTAL))" \
    "$INSTALLER_STEP" "$INSTALLER_TOTAL" "$INSTALLER_STAGE" \
    "$((SECONDS - INSTALLER_STARTED))"
}

# Runs a noninteractive operation with a heartbeat; stdout/stderr go to the log.
# Interactive commands (password prompts, mboxctl init) must NOT use this.
installer_run() {
  local start=$SECONDS heartbeat rc
  (
    ticks=0
    # Check frequently so a fast compiler command does NOT add a 5s delay.
    while sleep 0.2; do
      ticks=$((ticks + 1))
      if ((ticks % 25 == 0)); then
        printf '         … %s still running (%ss); log: %s\n' \
          "$INSTALLER_STAGE" "$((SECONDS - start))" "$INSTALLER_LOG"
      fi
    done
  ) &
  heartbeat=$!
  if "$@" >>"$INSTALLER_LOG" 2>&1; then
    rc=0
  else
    rc=$?
  fi
  kill "$heartbeat" 2>/dev/null || true
  wait "$heartbeat" 2>/dev/null || true
  if ((rc != 0)); then
    printf 'FAILED: %s, exit %s. Last build output:\n' "$INSTALLER_STAGE" "$rc" >&2
    tail -n 30 "$INSTALLER_LOG" >&2 || true
    return "$rc"
  fi
}

installer_task() {
  installer_run "$@"
  installer_ok
}

installer_failed() {
  local rc=$1
  ((rc != 0)) || return 0
  trap - ERR
  printf '\nINSTALLATION FAILED (exit %s) at step %s/%s: %s\n' \
    "$rc" "${INSTALLER_STEP:-0}" "${INSTALLER_TOTAL:-?}" "${INSTALLER_STAGE:-unknown}" >&2
  printf 'Details: %s\n' "${INSTALLER_LOG:-not created}" >&2
}

installer_done() {
  if ((INSTALLER_STEP != INSTALLER_TOTAL)); then
    printf 'INTERNAL ERROR: %s/%s steps completed\n' "$INSTALLER_STEP" "$INSTALLER_TOTAL" >&2
    return 2
  fi
  printf '\n[100%%] %s completed (%ss)\n' "$INSTALLER_LABEL" "$((SECONDS - INSTALLER_STARTED))"
  printf 'Full log: %s\n' "$INSTALLER_LOG"
  trap - ERR
}
