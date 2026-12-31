# Recording with several cameras: what we learned

Notes from setting up the Embarc Collective Studio with three network cameras, clip-on microphones, a mixer, and OBS on an
older Intel iMac, in December 2026. Your room will differ, but these are the problems we hit and what fixed them.
[`RUN-OF-SHOW.md`](./RUN-OF-SHOW.md) covers what to shoot.

## Cameras

- Put the lenses level with the eyes of someone seated, about 4 feet from the floor, with the eyes a third of the way down.
- One camera shows everyone. The others each film one person, from the opposite side, so the guest looks toward the lens.
  With two guests, turn the close-up slightly away from the other person, or their hands come into the picture.
- **Set exposure and white balance by hand, the same on every camera.** On automatic, ours disagreed, and one looked
  brighter and pinker than the next. Matching them before you film is much easier than correcting it afterward.
- If you do have to correct it, work on a copy, and check logos and skin. ffmpeg's `colorchannelmixer` takes a cast out,
  and `huesaturation` limited to one color range can put a logo's color back.
- Save each framing as a camera preset, and write down what each preset is for.

## OBS

- **Record at 30 frames a second on an older computer.** At 60, ours skipped about 97% of the frames across four files.
  Four 1080p files at 12 Mbps take about 22 GB an hour.
- **Put every camera on screen once before you record.** With one Source Record filter per camera, a camera that had not
  been on screen since OBS opened did not record. We open on a scene that shows all of them.
- **Change recording settings only while OBS is closed.** Changing the frame rate with it open left two empty camera files.
- If you control OBS from a script, avoid the WebSocket request `GetOutputList`. OBS crashed while answering it.
- Leave the computer alone while it records: no rendering, no transcribing.
- Record a full-length test, and compare the length and frame count of every file (`ffprobe`) before a guest arrives.

## Sound

- Turn the mixer on before OBS. If it came on later, quit OBS and open it again.
- Test one person at a time, with silence between them. A moving meter does not prove that every microphone works.
- After a break, check that every microphone is on and not muted. Ours were silent before one take.
- If the mixer sends one blended signal, nobody's volume can be changed on its own later. Set each level first, with
  normal speech peaking around -12 dB. You can still tell who said what: see "Who is speaking" in [`README.md`](./README.md).

## Lip sync

**Check every recording** ([`../sync/`](../sync/)). Our pictures reached OBS about 150 ms after the sound. Nothing on
the screen tells you so while you record.

## Lights, and a TV in the shot

- A light shows in the TV when it sits where the screen would bounce it into a lens. Move it to the side. Raising it in
  place was not enough.
- A thin straight streak that stays put when you move your lights comes from a ceiling light. Turn those off.
- A black page on the TV acts like a mirror, and white can glow. A mid-tone background hides faint reflections best.
- Tape the floor where the lights and cameras stand.

## Questions on a screen

- Show one question at a time on a screen the guests can see, with a countdown before the first and a timer beside it.
- Start recording a few seconds before the countdown ends, so the first word is never cut off.
- The time of each question is only right if someone moves to the next one when the talk moves on. In our first long take
  most were pressed at the end, so we picked clips from the transcript instead.
- Keep the keyboard off the table, or use a clicker. It shows in the wide shot.

## Picking and framing clips

- Before anyone leaves: look at a still from each camera, listen to a sentence from each person, and check the lip sync.
- Ask for each person's name, title, and company as they should appear on screen.
- Cut from the camera that shows whoever is talking. For 16:9, go to another camera for a few seconds with a cutaway (`over`
  with `"fit": "cover"`). For 9:16, set `crop_x` per camera, since the speaker is rarely in the middle.
- A 10-minute conversation gave us about 5 to 8 clips. Offer the guest the list, with the question each one answers and
  its length, and let them choose. Ask them to confirm customer names, figures, and promises.
- **When the guest is from another company,** give the clips that company's look: a brand folder for them, an opening
  picture with their logo and the question, and a closing one with their web address, where it was recorded, and the music
  credit. Put them in the cut as `image` segments with `"fit": "cover", "zoom": false`. Ask them to confirm the logo.
- In a vertical clip, leave out the lower third if it would touch the speaker's face.
