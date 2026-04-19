# Item Component Templates

Place manually captured item component images in this folder.

Recommended filenames:

- BFSword.png
- RecurveBow.png
- NeedlesslyLargeRod.png
- Tear.png
- ChainVest.png
- NegatronCloak.png
- GiantsBelt.png
- SparringGloves.png
- Spatula.png
- FryingPan.png

You can generate these with `python capture_items.py`.
You can auto-download the 10 base components with `python download_items.py`.
You can also manually download TFT set 16 component icons and place them here.
Use `python capture_items.py --report` to refresh the coverage manifest.

The V5 bot uses these filenames directly when matching item bench components.
Transparent PNG icons downloaded from the web are supported.

Startup will now report which component templates are still missing.
A `manifest.json` file is also written in this folder so you can quickly inspect coverage.
