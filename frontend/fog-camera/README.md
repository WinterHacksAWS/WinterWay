# Fog camera (experimental)

The website's second page, at `/fog-camera/`. It clears some fog from a photo or live camera, says roughly how foggy
the picture is, and marks people, bicycles, cars, motorbikes, buses and trucks.
Everything runs in the browser and no picture is uploaded.

Nothing here reads or changes WinterWay's trip results. It is not in PRD 3.0: the project
owner asked for it on 19 December 2026, and the same day made it part of the website.
**It misses vehicles and people, and must never be used to decide that a road is clear.**

## Run it

```
cd frontend
npm ci
npm run dev        # http://localhost:5173/fog-camera/
npm test           # both pages
npm run test:e2e   # both pages, built, in a real browser. The camera is simulated
```

The first start or build downloads the two models and checks their fingerprints (`npm run models`).
The trip planner also needs the local API: see the [main README](../../README.md#run-the-tests).
To run only this page's browser tests, build first, then
`npx playwright test --config playwright.fog.config.ts`.

A camera works only on `localhost` or over HTTPS.

## What it does

- Live camera or photo.
- Five looks: Light fog, Dense fog, Bright lines, Night boost and Off. (Cartoon was removed: it did nothing for seeing the road.)
- **Tune:** thirteen sliders, and the choice of object recognition (Automatic, Fast or Careful).
- **Compare:** drag the line to see the original beside the result.
- **Mark objects** on or off, full screen, frames a second.
- Tap the picture to hide the controls. The "Never drive by this picture" warning always stays.
- Remembers the settings, and keeps the screen on while the camera runs, where the browser allows it.

The features and layout follow [Fog Vision](https://fog-vision.netlify.app/), which the
owner gave as the model. Its page has no licence, so none of its code is used.
Its "Lane assist" is called Bright lines here, because it also marks other thin bright things.

## How it works

| Step | File | Machine learning? |
|---|---|---|
| Finds the fog: dark channel prior and a guided filter | `src/fog.ts` | No |
| Draws the look you see, on the graphics chip | `src/look.ts`, `src/settings.ts` | No |
| Makes a plain fog-cleared picture for the recognition | `src/clear.ts` | No |
| Recognises objects in that picture: YOLOX | `src/detect.worker.ts`, `src/boxes.ts` | Yes, already trained on everyday photos. We trained nothing |

Looks never change what is recognised. The live camera uses YOLOX-Nano once per
picture. A photo uses YOLOX-Tiny on the whole picture and on four overlapping parts,
which finds more small objects.

## What we measured

19 December 2026, Windows PC, Edge. 71 labelled photos (330 objects) from COCO128,
with even, artificial fog. "Found" means the right name and at least half the box.

| Fog: light getting through | Nano, original | Nano, fog cleared | Tiny, original | Tiny, fog cleared |
|---|---|---|---|---|
| 100% (none) | 48% | 48% | 56% | 56% |
| 50% | 42% | 46% | 51% | 56% |
| 25% | 34% | 46% | 42% | 54% |
| 12% | 22% | 40% | 29% | 51% |
| 6% | 4% | 35% | 12% | 45% |

Clearing the fog also adds some wrong boxes: at 25%, Nano went from 27 to 43.
Adding the four parts raised Tiny from 54% to 65% at 25%, and from 56% to 67%
without fog, but wrong boxes went from 40 to 92 and from 40 to 99.

Read these with care:

- Real fog thickens with distance and hides small things first. Even fog is easier.
- YOLOX was trained on COCO, which these photos come from, so true figures are probably lower.
- The fog was partly random, so a repeat differs by a point or so. The measuring script is not in the repository.

We also looked at 28 openly licensed photos, most of them foggy, from Wikimedia
Commons. It found distant cars, a bus and walkers in fog. It missed a car showing only
headlights and a car seen from far above, and called a bus a car. The limits for "Some" and
"Thick" fog, and the six looks, were chosen by eye on these same photos, so they prove nothing about new ones.

On the same PC the live camera showed 60 pictures and about 7 detections a second
at 1280 x 720. The live camera misses small, distant objects that a photo finds: it did not
see the cars in `e2e/cars-in-fog.jpg`, and photo mode did.

Not tested: real phones, Safari, Firefox, Indian roads, auto-rickshaws (the model
doesn't know them), snowfall, and night fog beyond a few photos.

## Putting it online

The web server must send these two headers for the page **and** its scripts, or
detection runs on one core, about three times slower:

```
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Don't send them for the trip planner: they could block its map background. That is why this page is
built apart, into `dist/fog-camera/`. `vite.config.ts` sends them on your own computer, and
`customHttp.yml` is meant to on Amplify Hosting. That has not been tried.
Some browsers, such as the one inside the Claude desktop app, accept the headers but
never start the extra threads. After 10 seconds the page then switches to one core by itself.
The models are not in Git. `npm run build` fetches them.

## Credits

- [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX), © Megvii Inc., Apache 2.0.
- [ONNX Runtime Web](https://onnxruntime.ai/), Microsoft, MIT.
- Methods: He, Sun and Tang, "Single Image Haze Removal Using Dark Channel Prior" (2009);
  He and Sun, "Fast Guided Filter" (2015).
- Test photo `e2e/cars-in-fog.jpg`: "Cars drive along the Firehole River through the
  fog", Wikimedia Commons, public domain. `e2e/camera.jpg` is a part of it, enlarged.

No code or model from the FogVisionAI repository is used either.
