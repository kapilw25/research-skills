---
name: infra-delete-instance
description: Before stopping or deleting a rented GPU instance - nothing running, new score rows published, every non-throwaway output folder in the bucket (not only what the job queue synced), every git-ignored box-only folder stored, code and pages pushed, then the last download that ends with SAFE TO STOP. preflight.sh checks all of it from a profile and never stops or deletes a box itself; only the owner does. Use whenever the owner asks to stop, destroy, delete or hand back an instance, or asks "is everything uploaded?".
---

# infra-delete-instance: nothing is lost when the GPU goes away

A rented box dies with everything on its disk. Three things were lost or nearly lost before this skill: result folders that a job queue
never synced (it uploaded only its own arm folders), a local copy that had not fetched for days, and a session transcript that had
diverged. The preflight turns "I think everything is uploaded" into a list that either ends in SAFE TO STOP or names what is missing.

**Project facts** (which folders, which bucket, the box-only command, the public page, size limits, the project's own last step) live in
the project's profile, `.claude/skill-profiles/infra-delete-instance.md`, one ```json block read by `preflight_profile.py`. Keys:
`repo`, `push_cmd`, `gpu_apps_cmd`, `gpu_ignore`, `gpu_job_patterns`, `output_folders` (a list of `glob:prefix`), `throwaway`, `bucket`,
`hf_cmd`, `env_file`, `box_skip`, `box_only_cmd`, `box_only_ok`, `sync_lock`, `hub_url`, `repo_max_gb`, `file_max_mb`, `ignored_min_mb`,
`pass_line`, `pass_extra`, `fail_line`. Unknown keys are refused; with no profile every default applies (no bucket, no public page). Nothing
project-specific is written here.

## Run it

```bash
bash <this skill's folder>/preflight.sh [--root R] [--profile P]              # check, read-only
bash <this skill's folder>/preflight.sh --sync-box-only [--root R]            # let the profile's box_only_cmd upload, then check
bash <this skill's folder>/preflight.sh --selftest                            # made-up folder tree, no network (23 checks)
```

Run it on the box, from the project. It prints four parts and one last line: `SAFE TO STOP` (the profile's `pass_line`) only when
every part passed, else `NOT SAFE TO STOP:` with one line per reason, exit 1. It never stops or deletes the instance and has no such
command in it; the selftest greps for one.

| Part | Checks | Fails when |
|---|---|---|
| 1 | GPU jobs | an app still computes (the profile may ignore a helper server), or a process matches the profile's job pattern |
| 2 | repo | uncommitted paths; commits not pushed or no upstream; a tracked file over the file size limit (or over the lower limit and now git-ignored), printed with its own `git rm --cached` line; an open merge or conflict markers; a history over the history limit |
| 3 | bucket | the login is not accepted (the account is named first); the listing fails; an output folder from the profile's list is not in the bucket under its prefix |
| 3b | box-only data | a git-ignored folder with files, not a venv or cache, not marked as allowed to die with the box, is not stored by the profile's box-only command (it reads the folder list on stdin, gets `check [--sync] <host>` and must exit 0); with no such command any such folder fails |
| 4 | public page | the profile's page does not answer 200 (skipped when none is set) |

The matching keys are `gpu_job_patterns`, `file_max_mb`, `ignored_min_mb`, `repo_max_gb`, `box_skip`, `box_only_ok` and `box_only_cmd`.

## Order: each step passes before the next

| # | Step | Passes when |
|---|---|---|
| 1 | nothing running | part 1 prints none |
| 2 | new score rows published | the project's publish command ran and the page shows the row |
| 3 | every output in the bucket | "missing from the bucket: 0" and part 3b prints no MISS |
| 4 | repo under the size gate; no tracked heavy file; no open merge | part 2 lists nothing |
| 5 | code and pages pushed | part 2: 0 uncommitted, 0 unpushed |
| 6 | final check | the last line is the pass line |
| 7 | the project's last step (sessions and repo copied to the owner's machine, named in `pass_extra`) | the project's own end line |
| 8 | stop or delete | owner only |

## Rules

- **Claude never stops or destroys the instance** (owner, Thu Nov 26 2026: "why did you STOP the machine? I never asked you to do so. I
  just told you to wrap up the work ... so that I can sync everything before I manually stop the instance"). Wrap-up means: push,
  upload, report "ready" and hand over the owner's last command. Never call the provider's stop or destroy command unless the owner's
  own words in that turn say "stop it" or "destroy it". A stop ordered for later runs only when every download is checksummed, no job
  runs, and the one notification has gone out first (a box can email, a local machine often cannot); stop keeps the disk, which is
  still billed, and destroy deletes it for good.
- **The queue's own sync is not proof; the bucket listing is.** A folder the queue logged as synced was still missing once.
- **A new kind of output never needs a new rule.** Part 3b lists every git-ignored folder, so anything new is covered by default.
  Exempt a folder only by adding it to `box_skip` (rebuilt by a setup script, or pushed as its own repo) or `box_only_ok` (the owner
  chose to lose it), with the reason beside it in the profile.
- **Before the push, nothing the owner reads by hand is git-ignored.** `git check-ignore -v` on the paper source, run records and picture
  sheets must print nothing; text belongs in git and heavy binaries in the bucket.
- **Throwaway folders** (speed tests, pilots, parity runs, markers) are listed and not required; add a name to `throwaway` only when the
  folder's numbers already live in a results file.
- **Commands come from the script, never from memory.** The untrack lines in part 2 are computed; copy them. Do not hardcode paths of
  heavy files. A push that fails with "fetch first" needs a fetch and merge, then the push again after `git status` is clean; never start
  a push while a merge is open (a push run mid-merge committed conflict markers into two logs).
- **Never discard the error of a step that decides "safe".** A sync run with its output thrown away printed only "sync FAILED" for both a
  missing token and a full bucket. The preflight names the account first and prints the first error of each failed upload.
- **Check the bucket's plan limit before a big sync.** A free bucket has a size limit; at the limit every upload fails with a 403
  "storage limit reached". Compare the bucket's size with the limit and the missing gigabytes first; a box that holds more than the room
  left cannot be saved into that bucket.
- **Split public from private by path, and default unknown paths to private.** Held-out layouts, scenes and rooms stay private. A
  server-side copy by content hash moves a file between buckets without a download; delete the source only after the destination's file
  count matches. Regexes in a secret scan must be linear, or a long base64 blob makes the scan quadratic.
- **Pack text in the bucket losslessly or not at all.** Give `tar` its `-C` before `-T` and use `set -o pipefail` (an empty archive
  exited 0 through a pipe); delete loose files only after the archive and its manifest are stored and a re-download matches by checksum;
  re-plan an upload from a fresh listing after any pack.
- **A long sync job writes the lock file named in `sync_lock`**; the hourly sync skips while it exists (under 12 hours old). Remove it
  when the job ends.
- **Run the agent session inside tmux on a new box**, before any job starts: every background job is a child of the session process, so it
  must outlive the connection. A session moved into tmux mid-run killed every job it had started.
- **Anything said in the session after the last download stays on the box**, so that download runs last.
- **Wait for listings one at a time.** Bucket listings, uploads and downloads together hit HTTP 429; many small files go at a fixed rate
  whatever the worker count.
- **Never put a person's push account in a suggested command**; the push script asks who is typing.

Related: `research-skills:gpu-watchdog` (the box while it runs), `research-skills:infra-pilot-first` (before a job); this skill is the
check after the last one.
