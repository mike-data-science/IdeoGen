# Site redesign handoff — 2026-11-17

## What changed

- Rebuilt the home, template catalog, and template overview around a shared dark media gallery style: Public Sans typography, restrained blue accent, consistent 1240 px content width, aligned cards, responsive grids, and visible keyboard focus.
- Gave the link input its own full-width row. On phones its placeholder is short enough to remain visible.
- Replaced decorative template art and fake recent projects with frames extracted from local example videos. Existing jobs are the only projects shown in Continue editing.
- Updated source selection and export to make the template demo explicit. The gaming reference is a thumbnail from the user-provided YouTube link, not a finished gameplay clip. Gaming setup and review now show the selected source, rather than the unrelated podcast video previously labeled as gameplay.
- Aligned the project, integrations, calendar, campaigns, and Video Intelligence surfaces with the shared palette and spacing. Template setup controls retain their existing behavior.

## Media provenance

| File | Source |
| --- | --- |
| frames/interview.webp | Local opus_clip_1.mp4 |
| frames/football-source.webp | Local football_raw_16x9.mp4 |
| frames/football-edit.webp | Local football_9x16.mp4 |
| frames/kinetic.webp | Local kinetic_viral_1.mp4 |
| frames/story.webp | Local story_sample_1.mp4 |
| frames/gaming-source.webp | Thumbnail of https://www.youtube.com/watch?v=Kyv61l2vF6M supplied by the user |

The gaming thumbnail is labeled “Reference thumbnail” in the UI. A real finished gaming split still needs suitable source footage and a render. Other template examples are pre-existing media; the template flow does not render a new output.

## Checks

- Production frontend build passes.
- Focused template and framing tests: 13 passed.
- Browser route checks at 375, 768, and 1440 px: no horizontal overflow or page errors on home, catalog, projects, template overview/source/setup/export, and source library. Analytics, campaigns, and integrations also passed when opened as fresh routes.
- Screenshots in this directory capture desktop home, catalog, template source, integrations, and mobile home.

The build still reports an existing large JavaScript chunk warning. Repository-wide diff checking reports an unrelated pre-existing trailing space in CreativeSetupV2.css.
