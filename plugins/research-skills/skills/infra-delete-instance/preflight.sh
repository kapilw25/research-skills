#!/bin/bash
# Pre-stop check for a rented GPU box (run ON THE BOX, from the project). Read-only unless --sync-box-only. It never stops, destroys or
# changes the instance: it only reads, and prints one verdict.
#
#   bash preflight.sh [--root R] [--profile P]                    # check
#   bash preflight.sh --sync-box-only [--root R] [--profile P]    # also let the profile's box_only_cmd upload, then check
#   bash preflight.sh --selftest                                  # made-up folder tree, no network
#
# Checks (folders, bucket, repos and commands come from the profile, see preflight_profile.py):
#   1 no GPU job running      2 the repo has nothing uncommitted, unpushed, too big, or half merged
#   3 every output folder is in the bucket    3b every git-ignored folder (box-only data) is stored by the profile's box_only_cmd
#   4 the public page answers (only when the profile names one)
# Last line: SAFE TO STOP (the profile's pass_line) only when every check passed, else NOT SAFE TO STOP with the reasons; exit 1.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ "${1:-}" = "--selftest" ] && exec python3 -I "$HERE/preflight_selftest.py"

ROOT="$PWD"; PROFILE=""; SYNC=0
while [ $# -gt 0 ]; do
    case "$1" in
        --root) ROOT="$2"; shift 2;;
        --profile) PROFILE="$2"; shift 2;;
        --sync-box-only) SYNC=1; shift;;
        *) echo "unknown argument: $1" >&2; exit 2;;
    esac
done
pargs=(--root "$ROOT"); [ -n "$PROFILE" ] && pargs+=(--profile "$PROFILE")
cfg=$(python3 -I "$HERE/preflight_profile.py" "${pargs[@]}") || exit 2
eval "$cfg"

REPO="${CFG_repo:-$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null || echo "$ROOT")}"
# the env file (a token for the bucket CLI and for the box_only_cmd) is read once, before any check
[ -n "$CFG_env_file" ] && [ -f "$REPO/$CFG_env_file" ] && { set -a; . "$REPO/$CFG_env_file" >/dev/null 2>&1; set +a; }
HOSTTAG=$(hostname -s 2>/dev/null || echo box)        # one bucket folder per machine: two machines never overwrite each other
bad=()
say() { printf '%s\n' "$*"; }
# size limits may be overridden for one run from the environment; a relative lock path is relative to the repo
CFG_repo_max_gb=${REPO_MAX_GB:-$CFG_repo_max_gb}; CFG_file_max_mb=${FILE_MAX_MB:-$CFG_file_max_mb}; CFG_ignored_min_mb=${IGN_MIN_MB:-$CFG_ignored_min_mb}
case "$CFG_sync_lock" in ""|/*) ;; *) CFG_sync_lock="$REPO/$CFG_sync_lock";; esac

# while a sync lock exists (written by a long job such as a bucket split, under 12 h old), --sync-box-only does nothing and says so
if [ "$SYNC" = 1 ] && [ -n "$CFG_sync_lock" ] && [ -f "$CFG_sync_lock" ] && [ -n "$(find "$CFG_sync_lock" -mmin -720 2>/dev/null)" ]; then
    echo "SKIPPED --sync-box-only: a sync lock exists ($CFG_sync_lock: $(head -c 120 "$CFG_sync_lock")). Remove the lock when the job ends."
    exit 0
fi

say "[1/4] GPU jobs"
apps=$(bash -c "$CFG_gpu_apps_cmd" 2>/dev/null | grep -Ev "$CFG_gpu_ignore" || true)
jobs=""; [ -n "$CFG_gpu_job_patterns" ] && jobs=$(ps -eo pid,args | grep -E "$CFG_gpu_job_patterns" | grep -v grep || true)
if [ -n "$apps$jobs" ]; then say "    RUNNING:"; printf '%s\n%s\n' "$apps" "$jobs" | sed '/^$/d; s/^/      /'; bad+=("a GPU job is still running")
else say "    none"; fi

say "[2/4] repo"
cd "$REPO" || { say "    cannot enter $REPO"; exit 2; }
dirty=$(git status --porcelain | wc -l | tr -d ' ')
ahead=$(git rev-list --count '@{u}..HEAD' 2>/dev/null || echo "?")
say "    $dirty uncommitted path(s), $ahead commit(s) not pushed (HEAD $(git rev-parse --short HEAD 2>/dev/null || echo none))"
[ "$dirty" = "0" ] || bad+=("uncommitted files: $CFG_push_cmd")
# "?" = no upstream: nothing says the commits are stored elsewhere, so it does not pass
[ "$ahead" = "0" ] || bad+=("unpushed commits (or no upstream branch): $CFG_push_cmd")

# files a push would refuse or regret: the commands are computed here, never typed from memory. A tracked file over the per-file gate, or
# a tracked file over the ignored size that .gitignore now sends to the bucket, is printed with its untrack command (the file stays on disk).
untrack=$( { git ls-files -z | xargs -0 -r stat -c '%s %n' 2>/dev/null | awk -v m=$((CFG_file_max_mb * 1048576)) '$1 > m {sub(/^[0-9]+ /, ""); print}'
             git ls-files -ci --exclude-standard -z | xargs -0 -r stat -c '%s %n' 2>/dev/null | awk -v m=$((CFG_ignored_min_mb * 1048576)) '$1 > m {sub(/^[0-9]+ /, ""); print}'; } | sort -u)
if [ -n "$untrack" ]; then
    say "    tracked files over ${CFG_file_max_mb} MB, or ${CFG_ignored_min_mb} MB+ and now git-ignored: untrack them, then push"
    printf '%s\n' "$untrack" | while IFS= read -r f; do say "      git rm --cached -- '$f'   # $(du -h "$f" | cut -f1)"; done
    bad+=("tracked heavy files listed in part 2: run the printed git rm --cached lines, then the push")
fi
# a merge left open, or conflict markers in the work tree
gitdir=$(git rev-parse --git-dir)
unmerged=$(git diff --name-only --diff-filter=U)
markers=$(git diff --check HEAD 2>/dev/null | grep "conflict marker" | cut -d: -f1 | sort -u)
if [ -f "$gitdir/MERGE_HEAD" ] || [ -n "$unmerged$markers" ]; then
    say "    merge not finished: ${unmerged:+unmerged $unmerged }${markers:+markers in $markers}"
    bad+=("finish the merge first (resolve the files above, git add, git commit), then the push")
fi
pack=$(git count-objects -v | awk '/size-pack/ {print $2}')        # KiB, the whole history
say "    repo history $(awk -v k="${pack:-0}" 'BEGIN {printf "%.2f", k/1048576}') GB (gate ${CFG_repo_max_gb} GB)"
[ "${pack:-0}" -le $((CFG_repo_max_gb * 1048576)) ] || bad+=("repo history over the ${CFG_repo_max_gb} GB gate: heavy files belong in the bucket; shrinking needs a history rewrite, ask the owner")

hfc() { if [ -n "${HFUVX:-}" ]; then uvx -q --from "${HF_UVX_SPEC:-huggingface_hub==1.30.0}" hf "$@"; else "$HFBIN" "$@"; fi; }
remote=""; BUCKET="$CFG_bucket"
if [ -z "$BUCKET" ]; then
    say "[3/4] output folders: the profile names no bucket, so none is required"
else
    say "[3/4] bucket $BUCKET"
    # a cache path the machine cannot create (a read-only root) kills the upload: fall back to the user cache
    [ -n "${HF_HOME:-}" ] && ! mkdir -p "$HF_HOME" 2>/dev/null && export HF_HOME="$HOME/.cache/huggingface"
    HFBIN=${CFG_hf_cmd:-$(command -v hf || ls /venv/main/bin/hf /root/.local/bin/hf 2>/dev/null | head -1)}
    [ -n "$HFBIN" ] || { command -v uvx >/dev/null && HFUVX=1; }
    # name the account first, so a missing token (401) and a full bucket (403) never both read "sync FAILED" with no reason
    who=$(hfc auth whoami 2>&1 | tail -1)
    case "$who" in *rror*|*401*|*nauthor*|*"Not logged"*|"") say "    login FAILED: $who"; bad+=("bucket login not accepted: ${who:-no answer} (is the token in the env file?)");; *) say "    account: $who";; esac
    lserr="${TMPDIR:-/tmp}/preflight_ls.$$"; : > "$lserr"; listfail=0
    prefixes=$(for spec in ${CFG_output_folders[@]+"${CFG_output_folders[@]}"}; do printf '%s\n' "${spec##*:}"; done | sort -u)
    for pre in ${prefixes:-""}; do
        part=$(hfc buckets ls "$BUCKET${pre:+/$pre}" 2>>"$lserr") || listfail=1
        remote="$remote
$part"
    done
    if [ "$listfail" = 1 ]; then say "    could not list the bucket: $(tail -n 2 "$lserr" | tr '\n' ' ')"; bad+=("bucket not readable")
    else
        missing=(); skipped=()
        for spec in ${CFG_output_folders[@]+"${CFG_output_folders[@]}"}; do
            pat="${spec%%:*}"; pre="${spec##*:}"
            for d in $pat; do
                [ -d "$d" ] || continue
                n=$(basename "$d")
                if printf '%s' "$n" | grep -qE "$CFG_throwaway"; then skipped+=("$n"); continue; fi
                printf '%s\n' "$remote" | grep -q " $pre/$n/\$" || missing+=("$pre/$n ($(du -sh "$d" | cut -f1))")
            done
        done
        say "    missing from the bucket: ${#missing[@]}"; for m in ${missing[@]+"${missing[@]}"}; do say "      $m"; done
        say "    not required (throwaway): $(printf '%s ' $(printf '%s\n' ${skipped[@]+"${skipped[@]}"} | sort -u))"
        [ "${#missing[@]}" -eq 0 ] || bad+=("upload the missing folders: hf buckets sync <local dir> hf://buckets/$BUCKET/<prefix>/<name>")
    fi
    rm -f "$lserr"
fi

box_dirs() {   # ignored folders, plus every folder holding ignored heavy files (pictures, PDFs, arrays, videos)
    git ls-files --others --ignored --exclude-standard --directory | while IFS= read -r p; do
        if [ -d "$p" ]; then printf '%s\n' "${p%/}"
        elif printf '%s' "$p" | grep -qiE '\.(pdf|png|jpe?g|mp4|gif|webp|npy|npz|usd[a-z]*)$'; then dirname "$p"; fi
    done | sort -u | awk 'NR == 1 || index($0, prev "/") != 1 {print; prev = $0}'
}
say "[3b/4] box-only folders (git-ignored, not a venv, cache or separately pushed repo)"
tmpl="${TMPDIR:-/tmp}/preflight_box_dirs.$$"
box_dirs | while IFS= read -r d; do
    [ -d "$d" ] || continue
    printf '%s' "$d/" | grep -qE "$CFG_box_skip" && continue
    printf '%s' "$d" | grep -qE "$CFG_box_only_ok" && continue
    [ "$(find "$d" -type f | wc -l | tr -d ' ')" = "0" ] && continue
    printf '%s\n' "$d"
done > "$tmpl"
nbox=$(wc -l < "$tmpl" | tr -d ' ')
if [ "$nbox" = "0" ]; then say "    none"
elif [ -z "$CFG_box_only_cmd" ]; then
    sed 's/^/      /' "$tmpl"
    bad+=("$nbox box-only folder(s) listed above and the profile has no box_only_cmd to store them: add one, or list a folder in box_only_ok when it may die with the box")
else
    synccmd=(); [ "$SYNC" = 1 ] && synccmd=(--sync)
    out=$(bash -c "$CFG_box_only_cmd"' "$@"' _ check ${synccmd[@]+"${synccmd[@]}"} "$HOSTTAG" < "$tmpl" 2>&1); rc=$?
    printf '%s\n' "$out"
    [ "$rc" = 0 ] || bad+=("box-only folders not stored (see the lines above): bash preflight.sh --sync-box-only, then read the first error")
fi
rm -f "$tmpl"

say "[4/4] public page"
if [ -z "$CFG_hub_url" ]; then say "    the profile names none"
else
    code=$(curl -s -o /dev/null -w '%{http_code}' "$CFG_hub_url")
    say "    $CFG_hub_url -> $code"
    [ "$code" = "200" ] || bad+=("public page not answering")
fi

echo
if [ "${#bad[@]}" -eq 0 ]; then
    say "$CFG_pass_line"; for l in ${CFG_pass_extra[@]+"${CFG_pass_extra[@]}"}; do say "$l"; done
else
    say "$CFG_fail_line"; for b in "${bad[@]}"; do say "  - $b"; done; exit 1
fi
