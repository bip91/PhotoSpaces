"""Retouching: the operations of a recipe (core/edits), applied in their order."""



# -- the retouching operations (docs/05, « Retoucher », 2026-12-20) ------------------------

def _white(w, h):
    from PIL import Image
    return Image.new("RGB", (w, h), "white")


def test_operations_apply_in_their_order_whatever_the_order_set():
    from photospaces.core.edits import Adjust, Crop, Effect, Orient, Recipe, Resize, Straighten
    recipe = (Recipe().with_operation(Resize(640)).with_operation(Effect("bw", 80))
              .with_operation(Crop(0.1, 0.1, 0.5, 0.5)).with_operation(Orient(1))
              .with_operation(Straighten(2.5)).with_operation(Adjust(light=12)))
    assert [op.kind for op in recipe.operations] == ["orient", "straighten", "crop", "adjust", "effect", "resize"]
    assert Recipe.from_list(reversed(recipe.to_list())) == recipe  # Kept in the universe, read back.
    assert recipe.with_operation(Effect("bw", 0)).get("effect") is None  # At 0 %: taken away.
    assert recipe.with_operation(Orient(4)).get("orient") is None  # Four quarter turns: none.


def test_turning_cropping_and_straightening_give_their_sizes_on_a_preview_too():
    from photospaces.core.edits import Crop, Orient, Recipe, Straighten
    recipe = Recipe((Orient(1), Crop(0, 0, 0.5, 0.25)))
    assert recipe.output_size((4000, 3000)) == (1500, 1000)
    image, size = recipe.apply(_white(400, 300), (4000, 3000))  # A preview, a tenth.
    assert size == (1500, 1000) and image.size == (150, 100)
    straight = Straighten(10)
    w, h = straight.output_size((4000, 3000))
    assert w < 4000 and abs(w / h - 4 / 3) < 0.01  # Its proportions kept.
    turned, _ = straight.apply(_white(400, 300), (4000, 3000))
    for corner in ((0, 0), (turned.width - 1, 0), (0, turned.height - 1), (turned.width - 1, turned.height - 1)):
        assert turned.getpixel(corner) == (255, 255, 255)  # No empty corner.


def test_light_warmth_and_effects_change_the_pixels_as_said():
    from photospaces.core.edits import EFFECTS, Adjust, Effect
    from PIL import Image
    grey = Image.new("RGB", (40, 30), (120, 120, 120))
    lighter, _ = Adjust(light=50).apply(grey, (40, 30))
    assert lighter.getpixel((0, 0))[0] > 120
    warmer, _ = Adjust(warmth=100).apply(grey, (40, 30))
    r, _, b = warmer.getpixel((0, 0))
    assert r > 120 > b
    red = Image.new("RGB", (40, 30), (200, 40, 40))
    half, _ = Effect("bw", 50).apply(red, (40, 30))
    full, _ = Effect("bw", 100).apply(red, (40, 30))
    assert len(set(full.getpixel((0, 0)))) == 1 and len(set(half.getpixel((0, 0)))) > 1
    for name in EFFECTS:  # Each works on a photo.
        assert Effect(name).apply(red, (40, 30))[0].size == (40, 30)


def test_an_edited_thumbnail_is_made_once_from_the_plain_one(tmp_path):
    """The grid shows the photo as edited: made from the cached thumbnail, kept
    under the recipe's digest (stable from run to run); a size is not the tile's."""
    from PIL import Image

    from conftest import make_photo
    from photospaces.core.edits import Crop, Orient, Recipe, Resize
    from photospaces.core.thumbnails import ThumbnailCache
    photo = make_photo(tmp_path / "photos" / "a.jpg", size=(400, 300))
    before = photo.read_bytes()
    cache = ThumbnailCache(tmp_path / "cache")
    plain = cache.get(photo)
    recipe = Recipe((Orient(1, False), Crop(0, 0, 0.5, 1)))
    assert recipe.digest == Recipe.from_list(recipe.to_list()).digest and len(recipe.digest) == 16
    edited = cache.get(photo, recipe)
    assert edited != plain and recipe.digest in edited.name
    with Image.open(edited) as image:
        assert image.size == (96, 256)  # Turned (300 × 400), half its width kept: 150 × 400.
    stamp = edited.stat().st_mtime_ns
    assert cache.get(photo, recipe) == edited and edited.stat().st_mtime_ns == stamp  # Made once.
    assert cache.get(photo, recipe.with_operation(Resize(640))) == edited
    assert cache.get(photo, Recipe()) == plain
    assert photo.read_bytes() == before
