# Feel++ public website

The bilingual Astro site lives in `site/`. Technical guides remain at
[docs.feelpp.org](https://docs.feelpp.org/). The old IBat / Ruby files in
the repository root are no longer part of the build.

## Local development

Use Node.js 24 and run the following from the repository root.

```sh
cd site
npm ci
npm run dev
```

Open `/fr/` or `/en/`. The root selects French for French browser locales
and English otherwise. Language switching preserves the current section.

## Editorial changes

- Update both languages in `site/src/pages/[lang].astro`.
- Add news in reverse chronological order to `site/src/news.ts`. Check that
  each Cemosis article slug works in both languages.
- The industrial structure image comes from the Cemosis CIFRE project.
  The urban view is the Ktirio Urban Building river-lake rendering.
  Ktirio also provides the gallery views (gui-soleil, downtown, river-lake).
  The chip photograph comes from the Cemosis Brain Organ-on-Chip project.

## Verification and release

From `site/`, run the following commands.

```sh
npm run check
npm run build
npx playwright install chromium
npm run preview -- --port 4368
npm test
```

The tests use Chromium and axe. Set CHROME to use an installed executable
or URL to test another local preview. The static output is in `site/dist/`.
From the repository root, build the image with
`docker build -f Dockerfile -t feelpp-www .`.

Pull requests build and test the site. Pushes to main in the upstream
repository also publish the site to feelpp.org through GitHub Pages.

## Media sources

All four films are silent. No synthetic geometries are used.

- Cahn–Hilliard uses the Feel++ slides EnSight export (32 ranks), field
  c, frames 2 to 241, contour 0.5. Colour shows lighting. The camera
  continues moving for two seconds at the final time.
- HiFiMagnet uses the Bitter BE-02-01M STEP benchmark and Gmsh surface
  mesh. It shows a component, not a computed magnetic field.
- Eye2Brain uses the 2021 eye-mesh.msh interfaces and the separate
  thermal recording heat-eye-cut.mp4 by Thomas Saigre.
- The JNL-G system diagram is from the Cemosis project page.

## Publications

The Website workflow refreshes the [FEEL collection](https://hal.science/FEEL)
at 00:37 Europe/Paris each night and on main pushes and manual runs. It
queries HAL for `collCode_s:FEEL`, validates each page, retains the latest
version per HAL ID and sorts by production date. Publication titles use
HAL translations when available, falling back to the original title.

Run `python3 scripts/test_harvest.py` and `python3 scripts/harvest.py`
from `site/` to refresh locally. Pull requests and offline builds use the
checked-in snapshot. The nightly build updates the Pages artifact without
writing commits. An unsuccessful refresh stops deployment and leaves the
previous site online. Retry via Actions → Website → Run workflow.

The four latest items appear below News. Search and filters run locally.
Maintain optional project cross-links by HAL ID in `src/Publications.astro`.
