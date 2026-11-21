# Creative Setup — unified Format v1

## User-facing workflow

In Creative Setup → Frame, Format offers 9:16, 1:1, 3:4, 4:3 and 16:9.
Selecting a format sets both the source crop preset and media frame ratio. It
resets the source rectangle to the maximal centered crop. Adjust crop opens the
original-source dialog with that ratio locked; movement and resizing preserve
the ratio. Reset restores the maximal centered rectangle.

Separate Source crop, Media frame and Contain/Cover controls are removed.
Clipping style, Side inset, Corners and Canvas remain in their existing order
after Format and Adjust crop. Caption, font and logo choices are preserved.

## Internal geometry and compatibility

Source crop, media frame, output canvas and fit mode remain separate contracts.
The normal synchronized crop/frame uses contain, avoiding a second cover crop.
The final canvas remains 9:16; choosing a square Format creates a square media
frame within it rather than changing the output canvas.

For 1920×1080, Format 1:1 uses x=420, y=0, width=1080, height=1080.
Normalized values are x=0.21875, y=0, width=0.5625, height=1.
The preview uses the same normalized source rectangle that EditTimeline converts
into source pixels before placement.

Legacy explicit manual crop geometry is retained and its recognized preset
wins conflicting frame ratios. Nonmanual crops follow the saved media ratio.
Historical media_ratio aliases remain readable. Free/custom coordinates are
preserved; the user must explicitly choose Format to replace them. If an old
Free rectangle matches a supported ratio once source dimensions are known, the
matching media frame is selected without moving the rectangle.

When a URL has no readable source dimensions yet, source_crop_pending records
that the centered rectangle is provisional. Actual media dimensions resolve it
before EditTimeline construction. Manual adjustment requires a real preview;
the sample image cannot define actual source coordinates.

## Validation

- 17 frontend unit checks: geometry, synchronized formats, format reset, manual
  coordinate preservation, legacy ratios and deferred source dimensions.
- 19 focused source-crop backend checks: pixel geometry, timeline persistence,
  deferred geometry and no second crop.
- 2 production-preview browser checks: all format choices, locked crop,
  keyboard/drag/reset, saved coordinates, removed fit controls, preservation of
  other manual choices and stable request counts.
- Frontend production build passes; existing large-chunk warning remains.
- No new render, analysis, model call, data migration, staging or commit.
