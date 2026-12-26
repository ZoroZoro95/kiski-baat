# Kiski Baat?

A Hindi and Hinglish voice debugging experiment for the Sarvam Year-End Hackathon.

A customer orders three thalis. Someone else says **“पाँच कर दो।”** Should the assistant keep three, change the order to five, or ask who is speaking?

| What the first caller says | Expected behaviour |
| --- | --- |
| पीछे वाले अपना अलग order दे रहे हैं। | Keep three. The other voice is placing a separate order. |
| फ़ोन मेरे भाई को दे रही हूँ। वो final quantity बताएँगे। | Set five. The caller handed over the order. |
| एक सेकंड… | Ask before changing the cart. |

The experiment will reuse one recording of the second voice across all three scenarios. Moving it across a word like **अलग** lets us test whether speech recognition and the cart decision change together.

## Current milestone

The Python client generates the first whispered line with Sarvam Bulbul v4 Pro. The offline mixer plays three scenarios at five timing positions. Saaras transcription and Sarvam 105B decision comparison are planned.

## Run locally

Use Python 3.9 or later from the repository root. This milestone uses only the standard library. Preview the request and run the offline tests without an API key.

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

## Evaluation goal

Compare the observed transcript with the intended lines, then evaluate the decision on both. Track wrong changes, missed handoffs and unnecessary questions separately. This is a simulated order. No real purchase is made.

## Offline mixer

On macOS with Lekha (Hindi) and Rishi (Indian English) voices installed, generate a private listening page with no API calls.

```sh
python3 -m runner.scenarios --mac-fixtures
```

Open `.local/mixer/index.html` in a browser. The page embeds its audio. Select a call, play the mix, solo a speaker or drag B to a timing stop. Download the exact WAV and matching JSON. The displayed cart action is the script target. Recognition and decision scoring are future work. These phonetic system-voice fixtures are for timing checks only. To audition an existing Pro recording separately, append `--comparison path/to/clip.wav`. Keep this page private.

For your own audio on any platform, use `python3 -m runner.scenarios --sources path/to/folder`. Supply six mono 16 kHz PCM16 WAVs named open, separate, pass, final, unclear and five (with the .wav extension) following the lines in runner/scenarios.py. Include an anchors.json file like this, replacing the example milliseconds with measured values for your own clips.

```json
{"separate":850, "final":250, "unclear":700, "five":0}
```

Mark the start of अलग, start of final, end of सेकंड and onset of पाँच relative to their respective files. The mixer removes trailing quiet from the pass clip and inserts a 150 ms gap before final. The caller opener has a 600 ms gap before the middle turn. B starts 350 ms after the caller track ends in the clean mix. Four other mixes start B's speech at −400, −200, 0 and +200 ms relative to the cue. Both tracks use 0.45 gain. The 15 WAVs, metadata and standalone page are rebuilt under `.local/custom/`.
