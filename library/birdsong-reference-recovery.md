# CF-08 · Mrs. Birdsong production references: located and verified

Status: read-only recovery record, 30 November 2026. This answers the CF-08 input step "locate exact approved CH-02-P / P2 and accessories A1/A2 … including other branches if necessary; verify bytes, hashes, approval status". Nothing was regenerated, re-uploaded or moved, and nothing was written to Astral Bloom.

## Where they are

CH-02-P, CH-02-A1 and CH-02-A2 were committed and registered on 29 November 2026. They live on the Astral Bloom branch `claude/admiring-rubin-x9n9jl`, which was never merged into main. That branch's tip is **`4ef6a3095f365208345fa358f4ac4c450b7a6ae8`**, the same commit every CharacterForge experiment already pins as the read-only Workshop suite. The files are therefore readable at that pinned revision:

| Reference | File at `4ef6a30` | Bytes | Pixels | SHA-256 (bytes verified 30 Nov) |
|---|---|---:|---|---|
| CH-02-P · production turnaround, revision 3 | [CH-02-P-Mrs-Birdsong-Production-Turnaround.png](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/docs/visual-references/characters/CH-02-P-Mrs-Birdsong-Production-Turnaround.png) | 3,943,120 | 3072 × 1536 RGB | `cc7cc5c947894b4679bcb9bd5c1e225ca0e340f64cf06120c241d837c096a638` |
| CH-02-A1 · seasonal hats | [CH-02-A1-Mrs-Birdsong-Seasonal-Hats.png](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/docs/visual-references/characters/CH-02-A1-Mrs-Birdsong-Seasonal-Hats.png) | 2,851,360 | 1774 × 887 RGB | `dea9504f3921b1775e6cd9f3d85bd4744261162b425d7dc83ab87577a5e4b013` |
| CH-02-A2 · personal accessories | [CH-02-A2-Mrs-Birdsong-Personal-Accessories.png](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/docs/visual-references/characters/CH-02-A2-Mrs-Birdsong-Personal-Accessories.png) | 2,278,499 | 1774 × 887 RGB | `d58bb4f43f19a1f4affdeae8b891c2656b4586101f3cfa4ded400611043cae0e` |
| CH-02 · canonical concept (on main too) | [CH-02-Mrs-Birdsong.png](https://github.com/sonomaserena/astral-bloom/blob/main/docs/visual-references/characters/CH-02-Mrs-Birdsong.png) | 2,817,147 | 1536 × 1024 RGB | `9e590a51f140efdf7a971609adc04f73840317331f4260e28f2d3904f4ddff7f` |

Each hash equals the one pinned in `workshop/registry.json` at that commit, under `resident-birdsong-p` and its `accessory_references`. All four paths share one file history: each sheet was added once, in commit `51d0cf8` (CH-02 earlier), and never changed. The pixels are the owner-supplied originals.

## Status of each reference

**CH-02-P is registered and owner-approved.** Revision 3 (`cc7cc5c9…`) passed the visual readiness review in [CH-02-P-readiness-review.md](https://github.com/sonomaserena/astral-bloom/blob/4ef6a3095f365208345fa358f4ac4c450b7a6ae8/workshop/reviews/CH-02-P-readiness-review.md):

- arms about 35° from vertical;
- background under each sleeve from armpit to cuff;
- profile in the same pose as front and back;
- no floor shadow;
- legs separate.

Revisions 1 (`0d501e0c…`) and 2 (`5724a6b5…`) were reviewed and rejected; neither was ever committed. Commit `2e54a5971489b14426af6e385a49a52a0366b709` records Serena's approval of the sheet, its production plan and the three crop boxes, all on 29 November. The note reads: "I approve of the CH-02-P sheet, its production plan and the three crop boxes." The approval is bound to the crop pixel hashes in the registry. The paid Meshy runs that followed are on the same branch.

So main's index, including the 29 November reconciliation in `89bbe3b`, under-reports CH-02-P. The image, path, hash and owner approval all exist; they simply were not merged.

**CH-02-A1 is registered, with readiness pending.** The review accepts the reference. It is not ready until a replacement mesh exists for the fit check, each hat has a perch point for Button, and the owner approves the exact reference and plan.

**CH-02-A2 is registered, with readiness pending.** The committed sheet already shows the corrected rule:

- glasses stay on in the knitting, tea and telescope vignettes;
- the telescope sits at one eye.

The review accepts the glasses and the knitting kit. The handheld telescope and teacup stay deferred by canon unless the owner scopes them in. Glasses fit still needs a mesh, and the owner still needs to approve the exact reference.

**CH-02-P2 was not found.** No file, registry entry, review or commit for a Birdsong P2 exists on any Astral Bloom branch or anywhere in its history. The only P2 in the repository is the Angler's CH-01-P2. The description in main's reconciliation (a simplified A-pose with more sleeve clearance, shallower cable relief, and removable glasses and hats) partly overlaps CH-02-P revision 3. That sheet already has the A-pose and the clearance, and it is drawn hatless and glasses-free. Its cable relief, however, is deep. If a separate P2 image was made, it exists only outside the repositories, such as in an image-generation conversation, and the owner would need to supply it.

## What this means for CF-08

- The three located sheets can be registered on main from these exact bytes, with no regeneration. That means merging the files and their registry entries from `4ef6a30`, or copying them byte for byte and checking the hashes above. This is an owner-authorized Astral Bloom change.
- The CH-02-P owner approval already exists. Whether it carries over to CharacterForge's modular reconstruction method, rather than to the Meshy run it was given for, is the owner's call. The approval note covers "the CH-02-P sheet, its production plan and the three crop boxes".
- P2 is the one real gap. Either the owner supplies the file, or the plan proceeds from CH-02-P revision 3 and drops P2.
- Canon is unchanged: CH-02 remains authoritative, and the live model, its approvals and its legacy pins are untouched.
