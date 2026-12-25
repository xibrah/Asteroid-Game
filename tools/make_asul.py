"""Asul, Vega Industries' operations manager. The author: "Asul is too perfect. don't give her a tell. that's the small
horror of her, too perfect part of the uncanny valley is her tell."
So: no seams, no glow, no metal. She passes as human. But everything is exact: a sleek dark chignon with no stray
hair, a spotless cream suit with no wear, and perfect left-right symmetry. The two standing frames are identical
(she doesn't breathe), and the walk is exactly even, step for mirrored step.
4 x 4 sheet of 32 x 44, feet on the bottom row. Uses tools/make_art.py. Run: python make_asul.py [out_dir]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(HERE, "..", "tools"), os.path.join(os.getcwd(), "tools"), "/tmp/bandtools"):
    if os.path.exists(os.path.join(d, "make_art.py")): sys.path.insert(0, d); break
from PIL import Image
import make_art as A

SKIN = A.SKIN[0]
HAIR = (87, 41, 75)            # a deep, even aubergine-black, glossy
SUIT = (255, 255, 235)         # spotless cream
TROUSERS = (194, 194, 209)

def asul():
    sh = A.person(SKIN, HAIR, "bun", SUIT, "suit", TROUSERS)
    out = sh.copy()
    T, H = 32, 44
    def cell(c, r): return sh.crop((c * T, r * H, c * T + T, r * H + H))
    def sym(img):                                     # exact symmetry: the left half, mirrored
        left = img.crop((0, 0, 16, H)); img = img.copy()
        img.paste(left.transpose(Image.FLIP_LEFT_RIGHT), (16, 0)); return img
    for r in range(4):
        stand = cell(0, r)
        if r in (0, 3): stand = sym(stand)
        out.paste(stand, (0, r * H)); out.paste(stand, (2 * T, r * H))     # no breath: both standing frames identical
        step = cell(1, r)
        out.paste(step, (T, r * H))
        if r in (0, 3): out.paste(step.transpose(Image.FLIP_LEFT_RIGHT), (3 * T, r * H))   # the other step, an exact mirror
    return out

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else HERE
    A.set_style("frontier")
    A.to_palette(asul()).save(os.path.join(out, "asul.png"))
