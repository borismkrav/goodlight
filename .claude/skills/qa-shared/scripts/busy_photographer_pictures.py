"""Draws random pictures for the seeded plans: mood boards, shot references and custom hero photos.

The app stores every picture as a JPEG made by `shrink_to_longest_side_jpeg`, with its width and
height kept beside it. This module draws a picture with Pillow (the Python image library), then
sends it through that same function, so the stored bytes are exactly what a real upload would
become. No picture file or download is needed, and the same seed draws the same pictures.

Each mood board draws all of its pictures from two colour palettes, so a board looks like one
mood and not like random noise. Five drawing styles (gradient, bokeh, colour blocks, horizon,
stripes) and seven shapes (landscape, portrait, square, wide, tall) give tiles of different sizes,
which is what a mood board's layout has to handle.
"""

import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from backend.plan.plan_reference_image import read_image_size, shrink_to_longest_side_jpeg
from busy_photographer_records import (
    PlanDraft,
    ReferenceDraft,
    ReferenceFolderDraft,
    make_id,
)
from busy_photographer_vocabulary import (
    MOODBOARD_CAPTIONS,
    MOODBOARD_FOLDER_NAMES,
    MOODBOARD_PALETTES,
    MOODBOARD_TAGS,
)

# Width to height, as whole numbers: landscape, portrait, square, wide and tall pictures.
PICTURE_SHAPES = ((3, 2), (2, 3), (1, 1), (4, 5), (16, 9), (5, 4), (9, 16))
PICTURE_STYLES = ("gradient", "bokeh", "blocks", "horizon", "stripes")

BOARD_CHANCE = 0.45
CUSTOM_HERO_CHANCE = 0.07
SHOT_REFERENCE_CHANCE = 0.20
MOST_PICTURES_PER_BOARD = 40
BIG_PLAN_SHOT_COUNT = 60

Color = tuple[int, int, int]


def pick_picture_size(*, rng: random.Random, longest_side_choices: range) -> tuple[int, int]:
    """Pick a width and height for one picture, using one of the common shapes.

    Args:
        rng: The seeded random generator.
        longest_side_choices: The pixel lengths the longer side may have. Small pictures keep
            the scratch database small, because the app stores the bytes in a table.

    Returns:
        (width in pixels, height in pixels).
    """
    shape_width, shape_height = rng.choice(seq=PICTURE_SHAPES)
    longest_side_px = rng.choice(seq=longest_side_choices)
    scale = longest_side_px / max(shape_width, shape_height)
    return round(shape_width * scale), round(shape_height * scale)


def paint_gradient(*, size: tuple[int, int], start_color: Color, end_color: Color, angle_degrees: float) -> Image.Image:
    """Fill a picture with a smooth blend from one colour to another along any angle.

    Pillow only makes a straight top-to-bottom gradient, so a larger one is rotated and then
    cropped back to the picture's size, which keeps the corners covered at every angle.

    Args:
        size: Width and height in pixels.
        start_color: The colour at the starting edge.
        end_color: The colour at the far edge.
        angle_degrees: Rotation of the blend.
    """
    width, height = size
    diagonal_px = int(math.hypot(width, height)) + 2
    mask = Image.linear_gradient(mode="L").resize(size=(diagonal_px, diagonal_px))
    mask = mask.rotate(angle=angle_degrees, resample=Image.Resampling.BICUBIC)
    left = (diagonal_px - width) // 2
    top = (diagonal_px - height) // 2
    mask = mask.crop(box=(left, top, left + width, top + height))
    return Image.composite(
        image1=Image.new(mode="RGB", size=size, color=end_color),
        image2=Image.new(mode="RGB", size=size, color=start_color),
        mask=mask,
    )


def paint_bokeh(*, rng: random.Random, size: tuple[int, int], palette: tuple[Color, ...]) -> Image.Image:
    """Draw soft out-of-focus lights on a dark gradient, like a night street.

    Args:
        rng: The seeded random generator.
        size: Width and height in pixels.
        palette: The colours to draw from.
    """
    width, height = size
    base = paint_gradient(size=size, start_color=palette[-1], end_color=palette[0], angle_degrees=rng.uniform(a=0, b=360))
    lights = Image.new(mode="RGBA", size=size, color=(0, 0, 0, 0))
    drawing = ImageDraw.Draw(im=lights)
    for _ in range(rng.randint(a=20, b=55)):
        radius = rng.uniform(a=0.02, b=0.10) * max(width, height)
        center_x = rng.uniform(a=0, b=width)
        center_y = rng.uniform(a=0, b=height)
        red, green, blue = rng.choice(seq=palette)
        drawing.ellipse(xy=(center_x - radius, center_y - radius, center_x + radius, center_y + radius), fill=(red, green, blue, rng.randint(a=50, b=150)))
    softened_lights = lights.filter(filter=ImageFilter.GaussianBlur(radius=max(width, height) * 0.004))
    return Image.alpha_composite(im1=base.convert(mode="RGBA"), im2=softened_lights).convert(mode="RGB")


def paint_color_blocks(*, rng: random.Random, size: tuple[int, int], palette: tuple[Color, ...]) -> Image.Image:
    """Draw two or three large soft-edged fields of colour, like an abstract painting.

    Args:
        rng: The seeded random generator.
        size: Width and height in pixels.
        palette: The colours to draw from.
    """
    width, height = size
    picture = Image.new(mode="RGB", size=size, color=rng.choice(seq=palette))
    drawing = ImageDraw.Draw(im=picture)
    for _ in range(rng.randint(a=2, b=3)):
        left = rng.uniform(a=0, b=0.5) * width
        top = rng.uniform(a=0, b=0.6) * height
        right = left + rng.uniform(a=0.35, b=0.8) * width
        bottom = top + rng.uniform(a=0.2, b=0.5) * height
        drawing.rectangle(xy=(left, top, right, bottom), fill=rng.choice(seq=palette))
    return picture.filter(filter=ImageFilter.GaussianBlur(radius=min(width, height) * 0.03))


def paint_horizon(*, rng: random.Random, size: tuple[int, int], palette: tuple[Color, ...]) -> Image.Image:
    """Draw a sky, a sun and two layers of dark hills, so the picture reads as a landscape photo.

    Args:
        rng: The seeded random generator.
        size: Width and height in pixels.
        palette: The colours to draw from. The first two make the sky, the third the sun.
    """
    width, height = size
    picture = paint_gradient(size=size, start_color=palette[1], end_color=palette[0], angle_degrees=rng.uniform(a=-12, b=12))
    drawing = ImageDraw.Draw(im=picture)
    sun_radius = rng.uniform(a=0.05, b=0.12) * min(width, height)
    sun_x = rng.uniform(a=0.2, b=0.8) * width
    sun_y = rng.uniform(a=0.25, b=0.5) * height
    drawing.ellipse(xy=(sun_x - sun_radius, sun_y - sun_radius, sun_x + sun_radius, sun_y + sun_radius), fill=palette[2])
    picture = picture.filter(filter=ImageFilter.GaussianBlur(radius=sun_radius * 0.25))
    drawing = ImageDraw.Draw(im=picture)
    for layer_index, darkness in enumerate((0.55, 0.3)):
        hill_color = tuple(int(channel * darkness) for channel in palette[-1])
        base_y = height * (0.62 + 0.14 * layer_index)
        points = [(0, height)]
        for step in range(0, 21):
            points.append((width * step / 20, base_y + rng.uniform(a=-0.09, b=0.09) * height))
        points.append((width, height))
        drawing.polygon(xy=points, fill=hill_color)
    return picture.filter(filter=ImageFilter.GaussianBlur(radius=1))


def paint_stripes(*, rng: random.Random, size: tuple[int, int], palette: tuple[Color, ...]) -> Image.Image:
    """Draw diagonal bands of colour with soft edges.

    Args:
        rng: The seeded random generator.
        size: Width and height in pixels.
        palette: The colours to draw from.
    """
    width, height = size
    picture = Image.new(mode="RGB", size=size, color=palette[0])
    drawing = ImageDraw.Draw(im=picture)
    band_width = max(width, height) / rng.randint(a=5, b=12)
    slant = rng.uniform(a=-0.6, b=0.6) * height
    band_count = int((width + abs(slant)) / band_width) + 2
    for band_index in range(band_count):
        left = band_index * band_width - abs(slant)
        points = [(left, 0), (left + band_width, 0), (left + band_width + slant, height), (left + slant, height)]
        drawing.polygon(xy=points, fill=palette[band_index % len(palette)])
    return picture.filter(filter=ImageFilter.GaussianBlur(radius=min(width, height) * 0.01))


def draw_picture_jpeg(*, rng: random.Random, palettes: tuple[tuple[Color, ...], ...], longest_side_choices: range) -> tuple[bytes, int, int]:
    """Draw one random picture and turn it into the JPEG the app would store.

    The picture is drawn in a random style from one of the given palettes, sometimes
    with film grain, saved as PNG, and sent through the app's own
    `shrink_to_longest_side_jpeg`. Using the app's function keeps the seeded bytes the
    same as an upload's, and `read_image_size` then reports the size the app would
    keep beside the picture.

    Args:
        rng: The seeded random generator.
        palettes: The palettes a picture may use. A board passes two.
        longest_side_choices: The pixel lengths the longer side may have.

    Returns:
        (JPEG bytes, width in pixels, height in pixels).
    """
    size = pick_picture_size(rng=rng, longest_side_choices=longest_side_choices)
    palette = rng.choice(seq=palettes)
    style = rng.choice(seq=PICTURE_STYLES)
    if style == "gradient":
        first_color, second_color = rng.sample(population=palette, k=2)
        picture = paint_gradient(size=size, start_color=first_color, end_color=second_color, angle_degrees=rng.uniform(a=0, b=360))
    elif style == "bokeh":
        picture = paint_bokeh(rng=rng, size=size, palette=palette)
    elif style == "blocks":
        picture = paint_color_blocks(rng=rng, size=size, palette=palette)
    elif style == "horizon":
        picture = paint_horizon(rng=rng, size=size, palette=palette)
    else:
        picture = paint_stripes(rng=rng, size=size, palette=palette)
    if rng.random() < 0.3:
        grain = Image.effect_noise(size=size, sigma=14).convert(mode="RGB")
        picture = Image.blend(im1=picture, im2=grain, alpha=0.06)

    png_buffer = io.BytesIO()
    picture.save(fp=png_buffer, format="PNG")
    jpeg_bytes = shrink_to_longest_side_jpeg(uploaded_image_bytes=png_buffer.getvalue())
    stored_size = read_image_size(image_bytes=jpeg_bytes)
    return jpeg_bytes, stored_size.width_px, stored_size.height_px


def build_mood_board(*, rng: random.Random, picture_count: int) -> tuple[list[ReferenceFolderDraft], list[ReferenceDraft]]:
    """Make a mood board: some folders, and pictures filed in them or left unfiled.

    The board's pictures use two palettes so the board looks like one mood. Most pictures
    are filed in a folder, some stay loose, and captions and tags are filled in to
    different degrees, because a real board is never filled in evenly.

    Args:
        rng: The seeded random generator.
        picture_count: How many pictures the board holds. The app allows at most 40.

    Returns:
        The folders, and the pictures. A picture's `folder_index` points into the folders.
    """
    folder_count = min(rng.choice(seq=(0, 0, 1, 2, 2, 3, 4)), picture_count // 2)
    folder_names = rng.sample(population=MOODBOARD_FOLDER_NAMES, k=folder_count)
    folders = [ReferenceFolderDraft(plan_reference_folder_id=make_id(rng=rng), folder_name=name) for name in folder_names]
    palettes = tuple(rng.sample(population=MOODBOARD_PALETTES, k=2))

    references = []
    for _ in range(picture_count):
        image_bytes, width_px, height_px = draw_picture_jpeg(rng=rng, palettes=palettes, longest_side_choices=range(560, 901, 20))
        is_filed = folder_count > 0 and rng.random() < 0.85
        references.append(
            ReferenceDraft(
                plan_reference_id=make_id(rng=rng),
                folder_index=rng.randrange(folder_count) if is_filed else None,
                caption=rng.choice(seq=MOODBOARD_CAPTIONS),
                tags=rng.sample(population=MOODBOARD_TAGS, k=rng.choice(seq=(0, 1, 2, 2, 3, 4))),
                image_width_px=width_px,
                image_height_px=height_px,
                image_bytes=image_bytes,
            )
        )
    return folders, references


def add_pictures(*, rng: random.Random, plan: PlanDraft) -> None:
    """Give an approved plan its pictures: a mood board, shot references and sometimes its own hero photo.

    About 45% of plans have a board. A plan with 60 or more shots gets a full board of 40
    pictures, so the biggest plan also has the biggest board. A board's plan has a
    one-in-five chance of reference pictures on one to four of its shots. About 7% of plans
    show their own hero photo instead of a city or place photo.

    Args:
        rng: The seeded random generator.
        plan: The plan to change in place.
    """
    live_shots = [shot for setup in plan.setups for shot in setup.shots if shot.shot_status != "removed"]
    is_big_plan = len(live_shots) >= BIG_PLAN_SHOT_COUNT
    has_board = is_big_plan or rng.random() < BOARD_CHANCE
    if has_board:
        picture_count = MOST_PICTURES_PER_BOARD if is_big_plan else rng.choices(population=[3, 4, 6, 8, 10, 12, 16, 24], weights=[8, 10, 14, 14, 12, 10, 8, 5], k=1)[0]
        plan.reference_folders, plan.references = build_mood_board(rng=rng, picture_count=picture_count)
        has_shot_references = live_shots and rng.random() < SHOT_REFERENCE_CHANCE
        if has_shot_references:
            palettes = tuple(rng.sample(population=MOODBOARD_PALETTES, k=2))
            for shot in rng.sample(population=live_shots, k=min(len(live_shots), rng.randint(a=1, b=4))):
                plan.shot_reference_images[shot.shot_id], _, _ = draw_picture_jpeg(rng=rng, palettes=palettes, longest_side_choices=range(480, 641, 20))
    if rng.random() < CUSTOM_HERO_CHANCE:
        palettes = tuple(rng.sample(population=MOODBOARD_PALETTES, k=2))
        plan.custom_image_bytes, _, _ = draw_picture_jpeg(rng=rng, palettes=palettes, longest_side_choices=range(800, 1201, 100))
        plan.photo_display_mode = "custom"
