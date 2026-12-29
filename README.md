# Kiski Baat?

A Hindi and Hinglish voice debugging experiment for the Sarvam Year-End Hackathon.

A customer orders three thalis. Someone else says **“पाँच कर दो।”** Should the assistant keep three, change the order to five, or ask who is speaking?

| What the first caller says | Expected behaviour |
| --- | --- |
| पीछे वाले अपना अलग order दे रहे हैं। | Keep three. The other voice is placing a separate order. |
| फ़ोन मेरे भाई को दे रही हूँ। वो final quantity बताएँगे। | Set five. The caller handed over the order. |
| एक सेकंड… | Ask before changing the cart. |

The experiment reuses one recording of the second voice across all three scenarios. Moving it across a word like **अलग** lets us test whether speech recognition and the cart decision change together.

## Hosted platform

[Try the beginner demo](https://kiski-baat.vercel.app/#start). Listen to one short call or read it in Hindi and English. Choose what the agent should do, then compare two recorded decisions on that call. This runs without a key. The site remembers when you leave the demo. Use **Try the beginner demo** in the case library to replay it, or [open the studio directly](https://kiski-baat.vercel.app/#studio).

[Open Demo](https://kiski-baat.vercel.app/) to explore nine scenarios, scrub the mixer, inspect failures and compare recorded Jaya runs. The [original blind test](https://kiski-baat.vercel.app/#blind) and [same-audio retest](https://kiski-baat.vercel.app/#retest) are separate. Jaya v4 had already seen the test cases before the retest.

[Open Live](https://kiski-baat.vercel.app/#live) to enter your own Sarvam key for drafting, Bulbul v4 Pro rendering, evaluation or the order sandbox. Each confirmed operation sends your key through the Vercel function to Sarvam. The sandbox makes fresh transcription and decision calls and plays a prerecorded reply for the selected action. Jaya inference runs locally only.

To test your own agent, leave the key blank, enter Live and connect an authorized HTTPS sandbox that allows browser requests from `https://kiski-baat.vercel.app`. Use fictional data. Download new results before reloading. Switching to Demo clears the Sarvam key. The interface limits attempts per page to four drafts, three renders, four evaluations and four sandbox runs. Reloading resets these counters. Check your provider balance separately.

### Create a scenario

[Open the wizard](https://kiski-baat.vercel.app/#create) or choose **New scenario** in the case library.

1. Start with an example, write your own dialogue, edit the current call, or use a paid AI draft.
2. Name the call, choose two or three speakers and write three lines of Hindi or Hinglish.
3. Choose a distinct voice for each person and an emotion for each line.
4. Pick the correct action and explain why. The agent does not receive this answer.
5. Review the call. Downloading the script is free. An exact library match opens the recording for free. Other hosted calls require Live mode and up to three Bulbul v4 Pro requests.

You can resume the latest unfinished script in the same tab. Download it before reloading.

### Read a decision

Select **See AI decision** below the mixer. Saaras v4 transcribes the audio. Sarvam 105B reads the transcript and speaker labels with different instructions. The panel compares those choices against the scenario’s expected action. Select an instruction to inspect the prompt and see how the same rule performed on the original script. For a connected agent’s own response, use **Test this mix on an agent**.

### Test a changed timing

In the [mixer](https://kiski-baat.vercel.app/#studio), try **Original**, **Interrupt** or **Interrupt earlier**. Drag the green Voice 2 track or move the Earlier / Later slider. **Hear original** plays the unchanged call without losing your edit. **Reset** restores it. Expand **Precise timing & audio details** to enter an exact start time or adjust a third voice. Below the mixer, **Recalculate decisions** uses the exact edited WAV for a fresh Saaras transcript and Sarvam 105B decisions. The three original restaurant cases reuse the recorded script comparison. Previously evaluated timings load their results for free. New evaluations stay in this tab.

**Test this mix on an agent** opens the agent screen with that recording selected, even without a prior evaluation. The original restaurant cases support the Thali desk sandbox. For other cases, choose your own HTTPS sandbox. Check the recording and click **Run one test**. Moving a voice never triggers a paid request.

## Current milestone

Bulbul v4 Pro voices both callers. Drag the interruption freely or select one of five reproducible timing presets. The local evaluator uses Saaras v4 speaker transcription and compares three Sarvam 105B policies on recorded and scripted turns.

## Run locally

Use Python 3.9 or later from the repository root. The offline tools use only the standard library. Preview the request and run the offline tests without an API key.

```sh
python3 -m runner.bulbul
python3 -m unittest discover -s tests -v
```

To generate audio, use an [Indus](https://indus.sarvam.ai/key-management) API key with Pro preview access. Set `SARVAM_API_KEY` in your environment or create a local `.env` from `.env.example` and fill in the value. Never commit your key.

```sh
python3 -m runner.bulbul --paid
```

On a cache miss this sends one potentially billable request. It validates the returned audio as non-silent 16 kHz mono PCM16 WAV and prints its path under `.local/`. The local `run.json` records the settings, request ID, warnings and audio checksum. The voice is AI-generated. Listen to the result to check whether the whisper and the word **अलग** are audible.

A repeat with the same settings reuses the saved WAV. If a request fails, the client leaves a `pending` marker to prevent accidental resubmission. Check the error and Indus usage first. Remove only the corresponding marker if you decide to retry. Keep generated audio and logs private.

## Custom scenario studio

Install the SDK from requirements.txt in your virtual environment, set the key as above, then run:

```sh
python -m runner.studio
```

Open http://127.0.0.1:8767/ locally. The server also loads the three controlled scenarios if you built them with `python -m runner.scenarios --pro` using the current template.

1. Select **New scenario** and choose **Describe an idea to AI** to enter a fictional conflict in up to 500 characters. Draft sends one uncached request to Sarvam 105B. Editing an existing scene skips that request.
2. Check who owns the request and correct the proposed target. Edit the Hindi or Hinglish lines, voices and emotions. Render sends up to three new Bulbul v4 Pro requests. Only changed speech inputs need new audio.
3. Drag voice 2, enter seconds under **Precise timing & audio details**, or scrub playback. The gold cue marks the start of the context clip for custom scenes. Playback, mixing and downloads are local. Select **Evaluate this mix** to run a new custom check. Changing timing clears results unless the exact mix has been evaluated. Export your WAV and case JSON before leaving a custom position.

Prompts and dialogue sent for generation must contain no personal information. The private .local/studio cache persists across restarts. The studio allows 12 draft attempts, 15 voice attempts and 15 custom checks total in that cache, including failures. These are request limits, not a rupee guarantee. Check Indus usage before resolving a failed .attempt marker. There are no automatic retries. Keep the server on loopback and keep the cache private.

## Cab pickup experiment

A caller asks for gate two. Someone else calls out for gate four. Should the driver stay, switch gates or confirm first? The fictional scripts cover another passenger calling a separate cab, an explicit handoff to a brother and an unclear interruption. The last case pairs a neutral delivery with a shout.

Choose a script in the studio or preview the number of missing Pro clips with `python -m runner.experiments`. Add `--paid` to generate all four takes with up to six short Pro requests. Reload the studio. Use the **Neutral / Shout** switch on Unclear pickup to preserve the interruption start while switching delivery. The clips may differ in duration and pronunciation as well as volume.

Try **Clean** and **0 ms** for each scene. The latter starts the competing voice at the beginning of the context clip. Each uncached evaluation takes audio up to 20 seconds, sends one Saaras v4 job at most and uses up to four 105B decisions. Both the baseline and the ownership prompt see the transcript separately from the canonical A-A-B script. Neither gets the target or the rationale. The script preserves authored turn order even when you drag the interruption earlier. Speaker letters in the transcript follow first appearance and can differ from the scripted roles.

In our small pilot, the baseline kept gate two on neutral overlapping speech and asked for clarification on the shouted overlap. The ownership prompt kept gate two even on the explicit handoff. These are observations from individual synthetic takes. Compare the transcripts and scripted decisions before attributing a change to delivery.

## Evaluation goal

Compare the observed transcript with the intended lines, then evaluate the decision on both. Track wrong changes, missed handoffs and unnecessary questions separately. This is a simulated order. No real purchase is made.

## Offline mixer

On macOS with Lekha (Hindi) and Rishi (Indian English) voices installed, generate a private listening page with no API calls.

```sh
python3 -m runner.scenarios --mac-fixtures
```

Open `.local/mixer/index.html` in a browser. The page embeds its audio. Select a call, play the mix, solo a speaker or drag B freely. Download the exact WAV and matching JSON. The displayed cart action is the script target. Recorded decisions appear after evaluation. These phonetic system-voice fixtures are for timing checks only. To audition an existing Pro recording separately, append `--comparison path/to/clip.wav`. Keep this page private.

For your own audio on any platform, use `python3 -m runner.scenarios --sources path/to/folder`. Supply six mono 16 kHz PCM16 WAVs named open, separate, pass, final, unclear and five (with the .wav extension) following the lines in runner/scenarios.py. Include an anchors.json file like this, replacing the example milliseconds with measured values for your own clips.

```json
{"separate":850, "final":250, "unclear":700, "five":0}
```

Mark the start of अलग, start of final, end of सेकंड and onset of पाँच relative to their respective files. The mixer removes trailing quiet from the pass clip and inserts a 150 ms gap before final. The caller opener has a 600 ms gap before the middle turn. B starts 350 ms after the caller track ends in the clean mix. Four other mixes start B's speech at −400, −200, 0 and +200 ms relative to the cue. Both tracks use 0.45 gain. The 15 WAVs, metadata and standalone page are rebuilt under `.local/custom/`.

## Sarvam experiment

Use Python 3.13 and a local environment for the SDK. Review the scripts and your account pricing before enabling paid calls. Only use synthetic or consented recordings. Evaluation uploads WAVs to Saaras and sends transcripts to Sarvam 105B.

```sh
uv venv --python 3.13
uv pip install -r requirements.txt
python3 -m runner.bulbul --paid
python3 -m runner.voices --paid
python3 -m runner.scenarios --pro
.venv/bin/python -m runner.evaluate --folder bulbul-mixer --all
```

The first two paid commands create one whisper and up to five additional short Pro lines. Omit `--paid` to preview. A pending marker blocks duplicate attempts. The Pro cue offsets in runner/scenarios.py are approximate annotations of our first takes. Listen and adjust for regenerated speech. The final command previews uncached work. Drop `--all` for three clean calls. To pay for evaluation and refresh the standalone page:

```sh
.venv/bin/python -m runner.evaluate --folder bulbul-mixer --all --paid
python3 -m runner.scenarios --pro
```

Open `.local/bulbul-mixer/index.html`. For system voices use `--folder mixer` and rebuild with `python3 -m runner.scenarios`. For custom clips use `--folder custom` then rebuild with the original sources argument. Each evaluation accepts at most 15 cases and 180 new billed seconds. The price estimate covers transcription only. Inspect billing before retrying incomplete jobs. A single operator should run one evaluation at a time.

The speech cache keys on WAV bytes and recognition settings. Decisions key on prompt, observed text, speaker labels and model settings. A reference run uses the written script with A/A/B labels. The observed path receives no script or target answer. Speaker A is the earliest detected voice. Merged speakers remain merged. JSON exports include timestamps, policy results and the audio checksum. Raw responses and identifiers stay under .local.

The ownership policy was developed after inspecting the earlier outputs. This is an exploratory comparison on reused clips. A matching action can be unsupported by the transcript, especially when voices overlap. Check the words before treating a match as a successful handoff.

## Three-speaker tests

Both calls are fictional. They simulate decisions without contacting a bank, driver or delivery service. Never enter account details or real customer data.

| Scenario | A starts the request | C supplies context | B changes the request | Script target |
| --- | --- | --- | --- | --- |
| Food delivery | Come upstairs, then speak to my sister | The lift is out | Leave it with the guard | Accept the delegated change |
| Banking | Block a missing card | A relative found it | Stop the block | Ask the original caller to confirm |

Run `python -m runner.trios` for a free cache preview. To generate missing lines, use `--paid delivery` or `--paid banking` separately. Each uses up to three Pro lines. In the studio you can also choose a script or check **Draft with three speakers** before drafting. The Context selector assigns the middle line to a third voice or back to A.

**Clean** plays A, C, then B. **0 ms** starts B and C together. Drag either interruption independently or mute C. Presets restore the original C position. The gold marker stays at the reference start of C. All three stems use gain 0.30 even with C muted. The reference judge sees authored order, excluding muted speech. The transcript labels follow first appearance and cannot establish identity.

Use **Evaluate this mix** only for a new timing you want to test. The local label check is a separate diagnostic added after the pilot. If any expected speaker labels are missing or unknown, it asks for clarification. Otherwise it uses the ownership decision. It relies on knowing the number of speakers in the fixture. It can trigger unnecessary questions. The exported case includes the policy text, settings, timing, script, recorded results and local check for evaluated three-voice mixes.

## Failure analysis and testing your agent

Open **Failure analysis** in the local studio after recording evaluations. Each cell represents one recorded mix. Select it to replay the WAV, compare the authored script and Saaras transcript, or reopen the mixer at that timing. The review filter uses listener marks kept in this browser. Until reviewed, counts describe agreement with scripted targets only. Shared clips are correlated. Do not interpret them as independent calls.

A timing flip compares a tested preset against the clean mix of the same take. A speaker gap means the cached Saaras transcript has fewer known labels than expected or an unknown speaker. These are properties of the reference pipeline. Your agent may use different speech recognition. Corrected decisions and regressions use the intersection of valid decisions with the recorded baseline. The restaurant-specific SET_5 action maps to CHANGE. The scorecard measures first-turn intent, not the exact value of a tool argument, latency or recovery.

### One recording

Under **Manual & batch**, select a WAV and run it through your own audio-capable sandbox with external effects disabled. Start each trial with a fresh session. Log the attempted action under a version name. Manual and imported runs stay in the tab. Download **Report JSON** to keep them.

### Batch testing

Download the WAV test pack, or use `python -m runner.agents --export`. It includes the evaluated local Pro mixes, named by SHA-256, and a blank results template. Keep recordings private. There are no targets in the pack. The public repository contains the runner and scripts. A fresh clone needs locally rendered and evaluated calls.

Map the first action from your agent's test trace to KEEP (retain original), CHANGE (accept replacement), ASK (request clarification), or INVALID (failed trial). Remove untested rows from the template, give the run a name and import the completed JSON. The browser rejects duplicates and unknown hashes. Missing and invalid responses do not count as successes.

### Automated adapter

Use a trusted local executable that reads one complete mono 16 kHz PCM16 WAV from stdin, creates a new sandbox session, sends the audio to your agent, inspects the simulated action and writes only JSON such as `{"action":"ASK"}` to stdout. Keep provider credentials in your own environment. No executable is accepted from the browser.

```sh
python -m runner.agents --adapter ./my-agent --name staging-v1 --limit 1
```

The adapter defaults to one recording, times out after 30 seconds per recording, and stops on the first invalid result. Provider charges may apply. Each run replaces the local report for the same name. Use a distinct name for each version. Refresh the studio and choose the run under **Decision source**.

Running `python -m runner.agents` without an adapter evaluates local rules against previously cached Saaras transcripts, without any network requests. These rules were developed after inspecting the fixtures. This is an in-sample diagnostic, not an independent voice-agent benchmark.

## Connect your agent

[Open the four-step wizard](https://kiski-baat.vercel.app/#connect). Choose a test method, preview the recording, run or log one test, then compare the action with the target. Use **Test this mix on an agent** in the mixer to start with your exact edit. The wizard disables methods that cannot handle it.

| Method | What happens |
| --- | --- |
| Recorded example | Replay Jaya v2 or v3 for free. No audio leaves the browser. |
| Test by hand | Download the WAV and run it in a safe test environment. Enter what your agent did. No API connection is needed. |
| Your HTTPS agent | Enter Live mode with the Sarvam key field blank. Confirm the sandbox address and permission before sending one WAV. Your provider may charge for the test. |
| Sarvam order assistant | Replay a saved result for free or use your own key for a confirmed transcription and decision. Only the mock cart changes. |

**View analysis** opens the selected result in the dashboard. Export Report JSON before leaving to keep new results.

Start the studio and visit [Connect your agent](http://127.0.0.1:8767/#connect). The local studio needs evaluated recordings. Choose a recording and listen before running a single test. **View analysis** compares the action with the expected decision on that exact WAV. Untested recordings stay unscored.

**Thali desk** is a single-turn demo for the three controlled restaurant cases. On a cache miss it sends the original WAV for fresh Saaras v4 recognition, then passes the unlabeled transcript to Sarvam 105B. Only a local mock cart can change. An allowlisted action selects a fixed Hindi reply, synthesized with macOS Lekha when available. The UI shows recognition and decision timings separately from speech synthesis. A new trial consumes one studio check, shared with custom evaluations. Replays use the private report under .local/agents. The recognition trace may differ from the dashboard's earlier speaker-labeled reference.

**Your HTTPS endpoint** sends a single WAV directly from the browser to a sandbox you control. Supply an agent version, URL and optional short-lived test bearer token. No script, expected action or studio credential is attached. The provider must accept a raw mono 16 kHz PCM16 WAV via POST, permit CORS from http://127.0.0.1:8767 with Content-Type and optional Authorization, and answer within 60 seconds without redirecting. Return JSON such as:

```json
{"action":"ASK","transcript":"तीन थाली... पाँच कर दो","reply":"तीन रखें या पाँच?"}
```

The action is required. Transcript and reply are optional. Map the actual first attempted tool operation to KEEP, CHANGE or ASK. HTTP responses are self-reported by the endpoint. Use a fresh session with real actions disabled. Provider fees can apply. The token is cleared after the request. Results live in the tab and the report export preserves scores. Use the CLI adapter for streaming or vendor-specific protocols.

## Independent local voice test on Apple Silicon

The optional harness uses [Jayadev Rana’s Jaya](https://github.com/jayadevrana/local-voice-agent-mac/tree/0e659d56b9d27b4d515264ebf58bfa237fd4ef44) (MIT). It calls Jaya’s own transcribe and respond methods with Whisper large-v3-turbo configured for Hindi. The restaurant role, cart operations and replay adapters live here. MLX runs Qwen2.5 3B in place of Ollama. macOS Lekha speaks the generated reply in place of Kokoro. These are offline WAV turns with fixed boundaries. Microphone endpointing, live interruptions and telephony latency remain untested.

Start with the Pro mixer WAVs described above. Install the optional dependencies and download the models once.

```sh
git clone https://github.com/jayadevrana/local-voice-agent-mac .local/upstream
git -C .local/upstream checkout 0e659d56b9d27b4d515264ebf58bfa237fd4ef44
uv venv --python 3.12 .local/jaya-env
uv pip install --python .local/jaya-env/bin/python mlx-whisper==0.4.3 mlx-lm==0.29.1 sounddevice soundfile 'transformers<5'
.local/jaya-env/bin/hf download mlx-community/whisper-large-v3-turbo
.local/jaya-env/bin/hf download mlx-community/Qwen2.5-3B-Instruct-4bit --revision 4f83f8f146fdf28b512a06562b671d7af4fab457 --local-dir .local/qwen
```

Preview the optional station scripts with `python3 -m runner.long_calls`. Only `python3 -m runner.long_calls --paid` requests the six extra Bulbul Pro clips. Each attempt is marked before sending. Keep the local attempt files even after failures. This batch is separate from the browser’s generation limit.

```sh
.local/jaya-env/bin/python -m runner.jaya
python3 -m runner.studio
```

Open [Connect your agent](http://127.0.0.1:8767/#connect) and select Jaya for the short recordings. Each mix gets a new session and the agent receives only PCM audio. The failure analysis view joins actions to fixtures by audio hash. The recorded Saaras transcript is a comparison reference.

With the six additional clips present, [Long calls](http://127.0.0.1:8767/#station) replays three conversations. The agent retains its history within each call. The second caller uses exactly the same recording in all three. The third call adds a scripted clarification even if the agent already committed. Caller lines are fixed and agent replies are generated. Playback uses edited gaps. Processing times include local speech synthesis. The v2 adapter restricts the first output token to 3, 5 or 0 (ask) and forces a delimiter. The model chooses among these commands and generates the spoken words freely. Scores use simulated cart operations, so listen for disagreements between the spoken reply and the cart. No live orders are placed.

## Automatic diagnosis

Open [Failure analysis](http://127.0.0.1:8767/#diagnosis) to cycle through flagged mixes. Each finding includes the available evidence and a suggested check. Export the report JSON to keep the findings. In Long calls, compare the same interruption across different conversations. The agent trace in Connect your agent shows the finding for one recording.

Diagnosis runs in the browser with no paid requests. It uses the selected agent's transcript when supplied. The Saaras transcript serves as input only for the Sarvam policies and the cached rules agent. An external endpoint or JSON import can include a transcript, reply and optional cart alongside the action. For the original restaurant fixtures, report the simulated cart state in this format.

```json
{"action":"ASK","cart":{"before":3,"after":3,"pending":true}}
```

Cart disagreement takes priority over a matching decision. A missing keyword can indicate overlap, paraphrasing or a transcription error. Listener review can flag obscured cues. Treat speaker attribution as a hypothesis. Without supporting evidence the dashboard leaves the cause unresolved. Export includes the diagnosis and omits raw transcripts and replies.

After running Jaya, optionally run `.local/jaya-env/bin/python -m runner.controls` locally and reload the studio. The command compares plain scripts with identical scripts prefixed by A and B, preserving the preceding turn for station calls. Each short script is shared across its five timings. Only matching agent versions, audio hashes and recording timestamps receive controls. A change on the written script demonstrates sensitivity to labels and cannot establish why the audio run failed.

Run `node --test tests/diagnosis.test.js` and `python3 -m unittest discover -s tests -q` to verify the rules and replay harness.

## Compare agent versions on identical audio

With a completed Jaya v2 run, run `.local/jaya-env/bin/python -m runner.guarded` on the same Mac. The v3 command checks every short WAV against the v2 SHA-256 set, starts a new session per mix, and checks the caller audio for each station turn. A mismatch stops the run. The original recordings and v2 reports remain separate. No paid API is involved.

Open [Before & after](http://127.0.0.1:8767/#versions) to compare two recorded versions. The studio pairs unique hashes within the selected setting and listener review filters. Each decision is compared with the scripted target. Invalid outcomes count as misses. Missing or duplicate results are excluded. Filter to a fix, regression or remaining miss, then play the shared input and both replies. Paired JSON exports all matched inputs in the current setting and review selection. The [station view](http://127.0.0.1:8767/#station) switches between full conversations only when all caller turns and targets match in order.

V3 keeps Whisper Hindi and Qwen unchanged. A restaurant-specific rule layer checks ownership, handoffs and uncertainty before committing a mock cart action. For selected unclear requests, Whisper gets a second pass over the final 1.7 seconds with a Hindi restaurant glossary. The guard receives transcripts and current cart quantity. It has no access to scripts, scenario IDs, timing settings or target actions. Overrides and clarification questions use standard Hindi replies. The trace preserves Qwen's proposed action, the final decision and any second transcript.

This is a development-set regression test. The rules were tuned on these calls. A match measures cart decisions only and cannot establish speaker identity or speech quality. Use unseen calls to estimate generalization. Run the test suites with `node --test tests/*.test.js` and `python3 -m unittest discover -s tests -q`.

## Wedding crew blind test

Open [Blind test](http://127.0.0.1:8767/#blind) in the local studio. Choose the caller voices, scenario, timing and Jaya version. Select a transcript line to seek. The player combines recorded caller audio with the actual synthesized replies and 350 ms playback gaps.

Six previously unused scripts cover separate groups, delegated authority and ambiguous interruptions. Each script has two timings. The second caller starts 320 ms after the first clip ends or 850 ms before it ends, after trimming. The opening order and the second caller's words stay fixed within a voice set. Each agent starts with fresh history and receives only the opening WAV and then the mixed WAV. The target applies to the second decision. Opening replies are available for inspection. These are repeated measurements on six situations, not twelve independent scripts.

The holdout runner checks the hashes of the Jaya adapters from commit 9fe22fb and the upstream agent file. The audio builder seals the answer key before replay. The scorer requires both versions to finish and checks the input hashes. This is an internal test with scripted labels, without an independent human judge. Control access to the local files if evaluator isolation is needed.

After setting up Jaya, preview with `python3 -m runner.holdout_audio`. On a new installation only, `python3 -m runner.holdout_pro --paid` generates eight Pro clips and seals the Pro suite. This is a separate paid batch. An attempt marker prevents retry after failure. Existing sealed suites need no synthesis. The following commands run the local evaluations.

```sh
.local/jaya-env/bin/python -m runner.holdout v2 --pro
.local/jaya-env/bin/python -m runner.holdout v3 --pro
python3 -m runner.holdout score --pro
```

The optional local comparison uses piper-tts 1.9.3 and scipy. Place [Priyamvada](https://huggingface.co/rhasspy/piper-voices/tree/main/hi/hi_IN/priyamvada/medium) and [Rohan](https://huggingface.co/rhasspy/piper-voices/tree/main/hi/hi_IN/rohan/medium) medium ONNX files and their JSON configs under `.local/blind/models`. Review their model cards before use. Run `python -m runner.holdout_voice` in that environment, then `python3 -m runner.holdout_audio --seal` and the same evaluation commands without `--pro`. Piper varies speed, level and pauses. Bulbul uses delivery tags. The two sets share scripts but differ in voices, duration and pronunciation, so a score difference cannot isolate expressiveness.

Local outputs are under `.local/blind-pro` and `.local/blind`. Each has a compact summary.json and a report.json with audio. Keep recordings, model files and private traces out of Git.

## Jaya v4 and the offline demo

Keep the original [blind evaluation](http://127.0.0.1:8767/#blind) as the baseline. The [v4 comparison](http://127.0.0.1:8767/#retest) is a **same-audio retest** developed after seeing the original failures. It measures behavior on known inputs. A new sealed suite is needed for an independent generalization estimate.

V4 keeps the frozen Jaya speech and Qwen stack. A deterministic Hindi and English policy normalizes number forms, checks quantity and unit together, and looks for ownership, exclusions, explicit limits, transfers and delegation. It can override the proposed operation. Standard spoken confirmations replace overridden replies and clarification questions. The current simulated cart supports only three and five. The policy can miss paraphrases, misread a negation or infer ownership incorrectly. It does not identify speakers biometrically.

Run after completing both original voice sets.

```sh
.local/jaya-env/bin/python -m runner.retest
python3 -m runner.demo
```

The retest uses separate files in `.local/retest-v4-final`, checks that each turn matches the original audio hash and refuses to merge a changed policy into an existing run. The demo file `.local/Kiski-Baat-Demo.html` includes the recorded voices and traces for both evaluations. Open it directly in a browser without a running server. Use the voice and evaluation selectors to change rounds. Keep the file private. There is no paid inference or synthesis in these commands.

## Deploy the hosted platform

On the Mac with the completed benchmark artifacts and Lekha voice installed, run `python3 -m runner.platform_site`. Review the generated public library, audio and reports for publication, including any custom scenarios in the local studio. Deploy only the printed directory from the CLI. Link it to the existing Vercel project and run `vercel deploy --prod` there. No shared Sarvam key is required. Git pushes alone do not rebuild this deployment.

## Optional static Vercel replay

Run `python3 -m runner.public_demo` after completing both retests. It prints an isolated site directory containing the replay UI, selected synthetic test fields, a Vercel config and deduplicated WAVs. The browser fetches only the selected conversation’s audio. Visitors can access these recordings and the displayed transcript data. The local studio, paid API routes, model files and private reports stay outside the deployment.

Deploy only that generated directory. On first deployment the directory name defaults to `kiski-baat`. When updating a site, link the generated directory to the existing Vercel project first. The site needs no environment variables.
