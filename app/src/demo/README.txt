IDEOGEN design preview

Development defaults to the demo workspace unless a preference was saved.
Open /?demo=1#dashboard to enable it explicitly; /?demo=0#dashboard opens real data.
The floating Demo workspace control switches modes. Production defaults to real data.

The sample dataset has six completed projects and nineteen clips. Its scores,
transcripts, publication metrics and campaign records are fabricated for UI review.
Bundled MP4s are illustrative motion previews of existing artwork, not analyzed clips.
Regenerate those small assets with: python scripts/generate_demo_media.py

Demo requests are answered in the browser. Unknown API requests are blocked,
generation/rendering/acquisition cannot start, and no backend data is written.
Editing and deleting samples affect memory only and reset on reload.
Real and demo project caches use different sessionStorage keys.

Populated: Dashboard, Projects, project clips, clip review, timeline editor,
analytics, integrations, campaigns and their videos, calendar, and source library.
Templates and System Lab retain their bundled examples. Advanced research panels
without sample data display an explicit unavailable state rather than invoking work.
