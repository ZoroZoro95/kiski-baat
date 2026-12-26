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

The Python client generates the first whispered line with Sarvam Bulbul v4 Pro. The mixer, Saaras transcription, Sarvam 105B decision comparison and interactive replay are planned.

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
