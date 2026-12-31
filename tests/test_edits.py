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


# -- « Corriger automatiquement » (2026-12-28): a balance measured once, kept as values ----

def _cast(colour, w=120, h=90, skin=False):
    """A gray card and a white paper under a tinted light; ``skin``: a face-coloured patch too."""
    from PIL import Image, ImageDraw
    r, g, b = colour
    image = Image.new("RGB", (w, h), (round(128 * r), round(128 * g), round(128 * b)))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, w // 3, h), fill=(min(255, round(235 * r)), min(255, round(235 * g)), min(255, round(235 * b))))
    draw.rectangle((w // 3, h // 2, w, h), fill=(20, 20, 20))
    if skin:
        draw.rectangle((w // 2, 0, w, h // 2), fill=(224, 172, 140))
    return image


def test_a_lamp_s_cast_is_taken_away_and_kept_as_values():
    from photospaces.core.edits import Balance, Recipe
    warm = _cast((1.06, 1.0, 0.90))
    found = Balance.measured(warm)
    assert found.blue > 1.05 and found.red < 0.98  # Less red, more blue.
    out, _ = found.apply(warm, warm.size)
    r, g, b = out.getpixel((80, 10))  # The gray card, gray again.
    assert max(r, g, b) - min(r, g, b) <= 6
    recipe = Recipe().with_operation(found)
    assert Recipe.from_list(recipe.to_list()) == recipe  # The values, read back: the photo does not change.
    assert recipe.to_list()[0]["op"] == "balance"


def test_nothing_neutral_nothing_moved_and_skin_is_not_gray():
    from PIL import Image
    from photospaces.core.edits import Balance
    orange = Image.new("RGB", (80, 60), (230, 120, 40))  # A dress on a stage: nothing to make gray.
    found = Balance.measured(orange)
    assert (found.red, found.green, found.blue) == (1.0, 1.0, 1.0)
    neutral = _cast((1, 1, 1), skin=True)  # Neutral light, a face: the face stays as it is.
    found = Balance.measured(neutral)
    assert all(abs(g - 1) < 0.03 for g in (found.red, found.green, found.blue))


def test_the_balance_applies_after_the_framing_and_before_the_sliders():
    from photospaces.core.edits import Adjust, Balance, Crop, Effect, Orient, Recipe
    recipe = (Recipe().with_operation(Effect("bw", 50)).with_operation(Adjust(light=10))
              .with_operation(Balance(1.1, 1.0, 0.9)).with_operation(Crop(0, 0, 0.5, 0.5)).with_operation(Orient(1)))
    assert [op.kind for op in recipe.operations] == ["orient", "crop", "balance", "adjust", "effect"]
    assert [op.kind for op in recipe.before("balance").operations] == ["orient", "crop"]
    assert not Balance()  # Nothing changed: no operation.


def test_a_turn_and_a_mirror_keep_the_same_part_of_the_photo():
    """Turned after a crop, or once mirrored: as turning the picture seen."""
    from PIL import Image, ImageChops
    from photospaces.core.edits import Crop, Recipe
    image = Image.effect_noise((80, 40), 90).convert("RGB")
    right, flip = Image.Transpose.ROTATE_270, Image.Transpose.FLIP_LEFT_RIGHT
    for recipe in (Recipe().with_operation(Crop(0.1, 0.2, 0.5, 0.6)),
                   Recipe().with_operation(Crop(0.1, 0.2, 0.5, 0.6)).mirrored(), Recipe().turned(1).mirrored()):
        seen, _ = recipe.apply(image, image.size)
        for changed, how in ((recipe.turned(1), right), (recipe.mirrored(), flip)):
            found, _ = changed.apply(image, image.size)
            assert found.size == seen.transpose(how).size
            assert ImageChops.difference(found, seen.transpose(how)).getbbox() is None
        assert recipe.turned(1).turned(-1) == recipe


def test_shadows_lit_in_one_click_a_little_more_at_each(tmp_path):
    from conftest import make_photo
    from photospaces.core import Library
    from photospaces.core.editable import EDITABLE
    from photospaces.core.edits import Adjust, Recipe
    make_photo(tmp_path / "p" / "a.jpg")
    library = Library()
    root = library.add_folder(tmp_path / "p")
    library.refresh(root)
    path = root / "a.jpg"
    library.edits.put({path: Recipe((Adjust(contrast=10),))})
    for shadows in (30, 60, 90, 100):
        EDITABLE.lighten(library, library.ids_of([path]))
        assert library.edits.get(path).get("adjust") == Adjust(contrast=10, shadows=shadows)
