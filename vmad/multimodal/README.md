# Multimodal V-MAD pilot (image claims)

**Question:** does letting V-MAD *look at* the image a claim talks about improve the verdict?

**Pilot set:** the 61 Snopes25 claims whose text refers to a still image (image, photo, photograph, picture, screenshot, meme). 50 are true and 11 are false.

## Method

1. `get_images.py` downloads each claim's image: the picture at the top of its Snopes page (`og:image`).
   - Only the image file is kept. The Snopes article text is never read.
   - The images are third-party content, so they are not committed. Run this script to re-create `images/`.
2. `describe_images.py` is the new **Look** step. Qwen2.5-VL-7B-Instruct (served with vLLM) describes each image.
   - The description covers content, recognisable people, visible text, image type, era clues, signs of manipulation, and how well the image matches the claim.
   - The model is told not to judge the claim.
   - Any mention of Snopes or fact-checking is removed from the description.
   - Output: `image_descriptions.json`.
3. `vmad_mm.py` runs debate, verify and decide with Qwen2.5-14B-Instruct, in two arms over the **same archived atomic facts and web/Wikipedia evidence** from the full run (`../full_run/V_full.jsonl`, retrieved 3 Dec 2026):
   - `text`: the archived evidence only (control).
   - `image`: the same evidence plus one extra item, `[IMG]`, which holds the vision model's description.
4. `compare.py` writes `mm_results.json`.

Both models ran on one A40 48 GB on RunPod, one after the other, on 10 Dec 2026.

## Results (n = 61)

| Arm | Accuracy (forced) | True right | Fake right | Answered | Accuracy on answered | Confident errors | Tokens / claim |
|---|---|---|---|---|---|---|---|
| Original full run | 80.3% | 39/50 | 10/11 | 57.4% | 91.4% | 3 | 5,135 |
| Text only (re-run) | 80.3% | 40/50 | 9/11 | 59.0% | 88.9% | 4 | 4,925 |
| With image | 78.7% | 38/50 | 10/11 | 60.7% | 75.7% | 9 | 5,725 |

- **No gain from the image.**
  - Only text right: 7 claims. Only image right: 6 claims (exact McNemar p = 1.0).
  - Confident errors rose from 4 to 9.
  - The verifier cited `[IMG]` on 23% of claims.
- **Where it helped:** snopes25-0452 (Assyrian deity statue). The description showed a modern excavation of the relief, and the verdict changed from FAKE to REAL, which is correct.
- **Where it hurt:** snopes25-0549 (New York from space after 9/11).
  - The vision model reported "no visible smoke or debris", although the plume is clearly visible.
  - The judge trusted the description and changed a correct REAL (p = 95) to FAKE (p = 10).
- **Reading:**
  - A 7B vision model's description is noisy evidence, and the judge weighs it like text evidence.
  - Most image claims ask whether a picture is *authentic*, and a description alone cannot settle that.
  - Better next steps:
    - a stronger vision model;
    - letting the verifier see the image directly;
    - reverse-image search for earlier copies of the picture;
    - a larger, more balanced image set.
