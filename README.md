> **WARNING:** This is a hobby aid. It is not a baby monitor and not a smoke or CO alarm. It can miss a sound or flash for the wrong sound. Never leave a child without the care you would give without it. Keep listed smoke and CO alarms, with visible or tactile signals where needed.

# sound-to-light-alert

[![ci](https://github.com/andrew-myers-collab/sound-to-light-alert/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/sound-to-light-alert/actions/workflows/ci.yml)

## Problem

A deaf or hard-of-hearing person can miss the doorbell, or a baby who cries in the next room. `soundlight` listens for a doorbell that it has learned and for the repeated pitched bursts of a baby cry. It then flashes a light, with a different pattern for each sound. It stores no audio. The PC package is pure Python 3 (standard library only). The firmware is CircuitPython 9 and reuses the same core files.

## How it works

Two detectors share one front end. The front end cuts the 16 kHz mono signal into 32 ms frames (hop 16 ms), measures the level of each frame, and tracks a slow noise floor. A frame is loud when it is 15 dB above the floor.

- Doorbell detector. A run of loud frames is an event. The detector builds a 48-band log spectrum of the event and compares it with the learned template (cosine similarity). It also checks that the event length fits the learned length window.
- Cry detector. Each loud frame goes through a low-pass filter, decimation to 8 kHz and an autocorrelation pitch search. A voiced frame has a strong pitch between 250 and 700 Hz. Runs of voiced frames of 0.3 to 2.0 s are cry segments. Three segments in 6 s, with enough voiced time, give a cry alert.
- Lights. A doorbell gives a white light: 3 flashes, 0.3 s on and 0.7 s off. A cry gives an amber light: 0.1 s on and 0.4 s off for 30 s after the last cry segment. Neither pattern exceeds 3 flashes in any 1 s.

## Quick start

Python 3.12 or later. No install step.

```
python -m soundlight demo
```

This writes synthetic files to `demo-out/`, listens to each file and compares the result with `soundlight/expected.py`. Run the tests with:

```
python -m unittest discover -s tests -t .
```

## Learn your doorbell

1. Record the doorbell three times as 16 kHz, mono, 16-bit WAV files. Keep each file to a few seconds, with the doorbell as the loudest sound.
2. Learn the template (2 to 5 recordings):
   `python -m soundlight learn d1.wav d2.wav d3.wav -o bell.json --name front`
3. Check a recording:
   `python -m soundlight listen room.wav --template bell.json`

`learn` refuses to write a template (exit code 1, rule `LRN002`) when two recordings differ too much or when a recording has no event. Use `--format json` for machine output and `-o FILE` to write the result to a file. Exit codes: `learn` 0 written, 1 refused, 2 usage or WAV error. `listen` 0 no event, 1 event found, 2 usage, WAV or template error. `demo` 0 all match, 1 any mismatch.

## Sample output

Real output of `python -m soundlight demo` (seed 1):

```
template front: 3 recordings, duration 1.46 to 2.21 s
bell.wav  DOORBELL  expected DOORBELL  OK
bell_noisy.wav  DOORBELL  expected DOORBELL  OK
bell_twice.wav  DOORBELL  expected DOORBELL  OK
other_chime.wav  no event  expected no event  OK
cry.wav  CRY  expected CRY  OK
cry_quiet.wav  CRY  expected CRY  OK
cry_short.wav  no event  expected no event  OK
speech_like.wav  no event  expected no event  OK
music_like.wav  no event  expected no event  OK
phone_ring.wav  no event  expected no event  OK
bell_and_cry.wav  CRY DOORBELL  expected CRY DOORBELL  OK
11 file(s): 11 OK, 0 mismatch
```

Real output of `listen`:

```
$ python -m soundlight listen demo-out/bell_and_cry.wav demo-out/cry_short.wav --template demo-out/bell_template.json
demo-out/bell_and_cry.wav: CRY at 4.82 s; DOORBELL front at 8.98 s (sim 1.00)
demo-out/cry_short.wav: no event
```

A doorbell time is the start of the event. A cry time is the end of the third segment. Times are frame times, so they can be up to 32 ms earlier than the sound.

## Rules table

| Rule | What it does |
|---|---|
| `EVT001` | Event: frames 15 dB above the floor, run of 0.1 s or more, gaps up to 0.15 s bridged. |
| `DBL001` | Doorbell: event length inside the template window and cosine similarity of 0.85 or more. One doorbell per template every 5 s. |
| `LRN001` | Learn: largest event of each recording, template is the normalized mean, length window is 0.8 x shortest to 1.2 x longest. |
| `LRN002` | Learn refusal: any pair of recordings with similarity below 0.80, or a recording with no event. |
| `CRY001` | Voiced frame: best NACF of 0.6 or more, f0 from 250 to 700 Hz, and the event level condition. |
| `CRY002` | Cry segment: voiced run of 0.3 to 2.0 s, a gap of 1 frame is bridged. |
| `CRY003` | Cry alert: 3 segments start in 6 s and voiced frames are 40 % or more of the 6 s window. No new alert for 30 s. |
| `LGT001` | Lights: white 3 flashes (0.3 s on, 0.7 s off); amber 0.1 s on, 0.4 s off for 30 s after the last segment. |
| `PRV001` | Privacy: no audio is written, no network module is imported (checked by a test). |

All constants are in `soundlight/config.py`. The firmware uses the same file.

## Synthetic results

The generator makes 3 learn files and 11 test files (see `soundlight/synth.py`). Values from the seed 1 run:

| File | Result | Measured |
|---|---|---|
| bell.wav | DOORBELL | event 1.82 s, similarity 1.00 |
| bell_noisy.wav | DOORBELL | event 1.58 s, similarity 0.99 |
| bell_twice.wav | 1 DOORBELL | second ring 3 s later is held off |
| other_chime.wav | no event | similarity 0.33 |
| cry.wav | CRY | voiced fraction 0.51 |
| cry_quiet.wav | CRY | voiced fraction 0.48 |
| cry_short.wav | no event | 2 segments only |
| speech_like.wav | no event | no cry segment found |
| music_like.wav | no event | notes last longer than 2.0 s, so no segment |
| phone_ring.wav | no event | event 2.03 s fits the length window, similarity 0.62; run is over 2.0 s, so no segment |
| bell_and_cry.wav | CRY then DOORBELL | cry alert 4.82 s, doorbell 8.98 s |

Levels use one scale: a full-scale sine is 0 dBFS, the same scale as the level measure in the code. A sound level is the level of the fundamental. The doorbell has its 2nd harmonic at -10 dB and its notes decay with a time constant of 0.4 s.

The sample table says `bell_noisy.wav` has noise at -35 dBFS. That cannot work with the rules as written. At -35 dBFS the noise floor sits only 15 dB under a -20 dBFS bell, so the bell never passes the 15 dB event rule. The generator uses noise at -55 dBFS (35 dB under the bell) for this file. Tested for the same file: noise at -45 dBFS gives an event of 1.12 s, and noise at -50 dBFS gives 1.39 s. Both are shorter than the learned window, so the bell is not matched. This shows that the doorbell match fails in loud rooms.

## Privacy

- The PC tools read a WAV file you name and keep nothing except the result text.
- The template holds 48 numbers and two durations (and a name and a recording count). You cannot rebuild a sound from it.
- The firmware never writes audio. It writes only `bell.json`.
- No code imports `socket`, `wifi`, `socketpool`, `_bleio`, `urllib` or `http`. A test checks this with the Python `ast` module.

## Firmware and wiring

Files: `firmware/code.py` plus the core files listed at the top of that file. It needs CircuitPython 9 or later on a board with `analogbufio` and an analog input. It uses `ulab.numpy.fft` when `ulab` is present, and the core FFT if not.

Parts and wiring (low voltage only, no mains):

- Power: a USB power bank or a 5 V USB supply.
- Microphone: an electret microphone with an amplifier module. Connect the output to the analog input `MIC_PIN`. Supply the module from the 3.3 V pin.
- Lights: one white LED and one amber LED, each with a series resistor, each switched by a small NPN transistor. Connect each transistor base (through a resistor) to `WHITE_PIN` or `AMBER_PIN`. Feed the LEDs from the 5 V USB line. Keep each LED current inside the limit of the transistor and the supply.
- Button: one push button between `BUTTON_PIN` and ground (the firmware turns on the pull-up).
- Pin names are at the top of `code.py`. Change them for your board.

Learn mode on the device:

1. Make the board drive writable. Create `boot.py` on the board with `import storage` and `storage.remount("/", readonly=False)`. The computer then cannot write to the drive. To edit files again, hold the board in safe mode or remove `boot.py`.
2. Hold the button for 3 s. The white LED comes on.
3. Ring the doorbell 3 times within 60 s. The amber LED blinks once for each ring that the board hears.
4. After the third ring, the white LED blinks 3 times and the board writes `bell.json`. If the amber LED blinks 5 times, the rings disagreed or the time ran out. Try again.

The firmware prints `OVERRUN` on the serial console when one 16 ms hop takes longer than 16 ms to process.

## Human verification status

Not done. A person must do these before the repository goes public:

- [ ] Learn two real doorbells. Ring each 20 times from the far room. Record hits and misses.
- [ ] Play 10 public-domain or consented infant cry recordings from a speaker at 3 m. Record detections. Never record a child without the consent of the parent. Do not commit any recording.
- [ ] Record 8 h of normal home sound (TV, talk, music, kitchen). Count false flashes of each kind.
- [ ] Firmware: no `OVERRUN` in 1 h. Learn mode works without a computer.
- [ ] Lights are visible across the room in daylight and are not glaring at night (dim setting).

## Limits

- The test sounds are synthetic. The result on real doorbells and real cries is not known.
- The firmware has not run on a board. Pure Python on a small board may be too slow for a 16 ms hop. The pitch step is the heaviest part. If `OVERRUN` appears, the firmware needs a faster board or a lighter pitch step.
- Analog capture with `analogbufio` restarts on each read. The firmware has not checked for gaps between reads.
- The match uses the event length and a coarse spectrum. A loud room shortens the event and can cause a miss. A different sound with the same length and spectrum can cause a false flash.
- Any pitched sound of 0.3 to 2.0 s counts as a cry segment, including a doorbell, a chime or a phone. Three of them in 6 s can raise a false cry alert.
- The noise floor falls at once and rises slowly (1 % of the gap per frame) and only on quiet frames. A sound that stays 15 dB over the floor for a long time keeps the floor low.
- The pitch search finds lags for 250 to 727 Hz. A higher pitched sound can appear as a lower pitch at twice the lag.
- The firmware does not use radio, Wi-Fi, cloud or apps, and no video. It does not detect smoke or CO alarms. See the sibling repository `smoke-alarm-alert` for that topic.
- Core modules import only `math` from the standard library. They import their sibling modules from the `soundlight` package. `engine.py` joins the detectors and is also a core module (the firmware uses it).

All data is synthetic.

## License

MIT. See `LICENSE`.

## References

1. W3C Audio EQ Cookbook (Working Group Note, 8 June 2021): the 3500 Hz low-pass biquad.
2. W3C WCAG 2.2 (Recommendation, October 2023), success criterion 2.3.1 Three Flashes or Below Threshold: the flash limit.
3. LaGasse, Neal, Lester, "Assessment of infant cry: acoustic cry analysis and parental perception", Ment. Retard. Dev. Disabil. Res. Rev. 11(1), 2005: typical cry f0 of about 400 to 600 Hz.

The spec marks the date of reference 2 and all of reference 3 as written from memory. A person must check them. No listing standard applies to this aid and it makes no safety claim.
