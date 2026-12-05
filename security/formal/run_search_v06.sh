#!/usr/bin/env bash
# Bounded diagnostic runs, not a release or proof acceptance gate.
set -euo pipefail
if (( $# < 2 || $# > 3 )); then
    echo "Usage: $0 OUT_DIR {witness|full|sources-precompute|sources-prove|auto-precompute|original-precompute} [lemma]" >&2
    exit 2
fi
out=$(realpath "$1")
mode=$2
threads=${THREADS:-16}
mem=${MEMORY_MAX:-48G}
runtime=${RUNTIME_MAX:-20min}
[[ $threads =~ ^[1-9][0-9]*$ ]] || exit 2
[[ $mem =~ ^[1-9][0-9]*G$ ]] || exit 2
cd "$out"
sha256sum -c SHA256SUMS
lemma=""
args=()
case "$mode" in
    witness)
        lemma=${3:?Specify a witness lemma}
        case "$lemma" in
            honest_handshake_reachable|honest_resume_reachable|late_compromise_reachable|early_open_not_forward_secret) ;;
            *) echo "Unknown witness lemma" >&2; exit 2 ;;
        esac
        model="$lemma.spthy"
        args=(--prove="$lemma" --stop-on-trace=SEQDFS --bound="${PROOF_BOUND:-30}")
        ;;
    full)
        lemma=${3:?Specify a universal lemma}
        case "$lemma" in
            client_agreement_or_compromise|server_agreement_or_compromise|server_accept_unique|matching_honest_session_secrecy|matching_root_resume_tag_origin|matching_root_resume_activation_agreement|matching_resume_session_secrecy|resume_activation_unique|matching_honest_control_secrecy|matching_honest_up_secrecy|matching_honest_down_secrecy|matching_resume_control_secrecy|matching_resume_up_secrecy|matching_resume_down_secrecy) ;;
            *) echo "Unknown universal lemma" >&2; exit 2 ;;
        esac
        model=full_split.spthy
        args=(--prove="$lemma" --bound="${PROOF_BOUND:-30}")
        ;;
    sources-precompute) model=full_sources.spthy; args=(--precompute-only) ;;
    sources-prove)
        model=full_sources.spthy
        lemma=received_sid_sources
        args=(--prove="$lemma" --bound="${PROOF_BOUND:-30}")
        ;;
    auto-precompute) model=full_original.spthy; args=(--auto-sources --precompute-only) ;;
    original-precompute) model=full_original.spthy; args=(--precompute-only) ;;
    *) echo "Unknown mode" >&2; exit 2 ;;
esac
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
unit="mbox-v06-$stamp"
log="$out/${mode}${lemma:+-$lemma}-$stamp.log"
printf 'Unit: %s.service\nLog: %s\n' "$unit" "$log"
set +e
sudo systemd-run --unit="$unit" \
    --uid="$(id -u)" --gid="$(id -g)" \
    --working-directory="$out" --setenv="PATH=$PATH" --setenv="HOME=$HOME" \
    --property=MemoryAccounting=yes --property=CPUAccounting=yes \
    --property="MemoryMax=$mem" --property=MemorySwapMax=0 \
    --property="CPUQuota=$((threads * 100))%" --property=OOMPolicy=kill \
    --property="RuntimeMaxSec=$runtime" --property=TimeoutStopSec=30s \
    --property=KillMode=control-group --wait --pipe --collect \
    "$(command -v tamarin-prover)" "$model" "${args[@]}" \
    --derivcheck-timeout=300 --quit-on-warning \
    +RTS "-N$threads" -RTS 2>&1 | tee "$log"
rc=${PIPESTATUS[0]}
set -e
if (( rc != 0 )); then
    echo "INCOMPLETE: process exited $rc; inspect $log" >&2
    exit "$rc"
fi
if [[ -n $lemma ]]; then
    if grep -Eq "^[[:space:]]*$lemma[[:space:]]+\((exists-trace|all-traces)\): verified([[:space:]]|$)" "$log"; then
        echo "VERIFIED by Tamarin: $lemma (review model scope and full log)"
    else
        echo "NOT VERIFIED: inspect $log" >&2
        exit 1
    fi
else
    echo "Precomputation finished; this does not prove a lemma."
    grep -Ei 'raw sources|refined sources|partial deconstructions|wellformedness' "$log" || true
fi
