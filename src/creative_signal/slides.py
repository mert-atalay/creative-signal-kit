"""Build editable slides from a validated Creative Signal design packet."""

from base64 import b64decode
from io import BytesIO
from unicodedata import east_asian_width

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

from .design import validate_design


def emu(pixels):
    # PowerPoint measures geometry in English Metric Units. Use 96 px per inch.
    return round(pixels * 9525)


def rgb(hex_color):
    return RGBColor.from_string(hex_color[1:].upper())


def panel(slide, name, box, color, opacity=100):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *map(emu, box))
    shape.name = name
    shape.shadow.inherit = False
    shape.line.fill.background()
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    if opacity < 100:
        # python-pptx has no public alpha setter. Keep the scrim independently editable.
        alpha = OxmlElement("a:alpha")
        alpha.set("val", str(opacity * 1000))
        shape._element.spPr.solidFill.srgbClr.append(alpha)
    return shape


def fitted_size(text, width, height, largest):
    """Estimate wrapping without loading any system font or measuring remotely."""

    def advance(char):
        if east_asian_width(char) in ("W", "F") or char in "MW@%":
            return 1
        return 0.35 if char in " .,:!'ilI" else 0.68

    words = [sum(map(advance, word)) for word in text.split(" ")]
    size = largest
    while size > 2:
        lines = 1
        used = 0
        for word in words:
            length = word * size
            if used and used + length > width:
                lines += 1
                used = 0
            # CJK and unbroken strings can wrap within a word.
            while length > width:
                lines += 1
                length -= width
            used += length + size * 0.35
        if lines * size * 1.24 <= height:
            return size
        size *= 0.94
    return size


def label(
    slide,
    name,
    text,
    box,
    size,
    color,
    *,
    fill=None,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.MIDDLE,
):
    _, _, width, height = box
    if fill:
        shape = panel(slide, name, box, fill)
    else:
        shape = slide.shapes.add_textbox(*map(emu, box))
        shape.name = name
    frame = shape.text_frame
    frame.margin_left = frame.margin_right = 0 if not fill else emu(width * 0.07)
    frame.margin_top = frame.margin_bottom = 0
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = anchor
    frame.text = text
    size = fitted_size(
        text, width * (0.86 if fill else 1), height * (0.86 if fill else 1), size
    )
    for paragraph in frame.paragraphs:
        paragraph.alignment = align
        paragraph.space_before = paragraph.space_after = Pt(0)
        paragraph.font.name = "Arial"
        paragraph.font.bold = True
        paragraph.font.size = Pt(size * 0.75)
        paragraph.font.color.rgb = rgb(color)


def picture(slide, name, uri, box, *, contain=False):
    """Use native center crop so an editor can recover the entire photo."""
    x, y, width, height = box
    raw = BytesIO(b64decode(uri.split(",", 1)[1], validate=True))
    with Image.open(raw) as image:
        aspect = image.width / image.height
    ratio = aspect / (width / height)
    if contain:
        width, height = min(width, height * aspect), min(height, width / aspect)
    shape = slide.shapes.add_picture(raw, *map(emu, (x, y, width, height)))
    shape.name = name
    if not contain:
        if ratio > 1:
            shape.crop_left = shape.crop_right = (1 - 1 / ratio) / 2
        else:
            shape.crop_top = shape.crop_bottom = (1 - ratio) / 2


def page(slide, packet, draft, photo, part):
    w, h = draft["width"], draft["height"]
    unit = min(w, h)
    pad = unit * 0.055
    content = w - 2 * pad
    palette = packet["palette"]
    bg = palette[0]
    light = sum(
        component * weight for component, weight in zip(rgb(bg), (0.3, 0.6, 0.1))
    )
    fg = palette[1] if len(palette) > 1 else ("#FFFFFF" if light < 145 else "#111111")
    accent = palette[2] if len(palette) > 2 else fg
    layout = draft["layout"]
    full = (0, 0, w, h)
    panel(slide, "Background", full, bg)
    cta_h = 0.095 * unit
    footer = h - pad - cta_h
    title_bottom = footer - 0.032 * unit
    if layout == "type":
        title_top = pad + 0.12 * unit
        if photo:
            # A short strip leaves the headline first in the reading order.
            picture(slide, "Photo", photo, (pad, 0.54 * h, content, 0.24 * h))
            title_bottom = 0.54 * h - pad
    else:
        split = layout == "split"
        photo_box = (0, 0, w, 0.60 * h) if split else full
        if photo:
            picture(slide, "Photo", photo, photo_box)
            if not split:
                panel(slide, "Tint", full, bg, opacity=65)
        else:
            label(
                slide,
                "Photo placeholder",
                "Add photo",
                (pad, 0.27 * h, content, 0.09 * unit),
                unit * 0.035,
                accent,
                align=PP_ALIGN.CENTER,
            )
        title_top = 0.60 * h + 0.025 * unit if split else 0.40 * h

    if draft["logo"]:
        picture(
            slide,
            "Logo",
            draft["logo"],
            (pad, pad, 0.40 * w, 0.085 * unit),
            contain=True,
        )
    else:
        badge = layout == "split" and photo is not None
        badge_width = min(0.42 * w, max(0.18, len(packet["brand"]) * 0.030) * unit)
        label(
            slide,
            "Brand",
            packet["brand"],
            (pad, pad, badge_width if badge else 0.42 * w, 0.08 * unit),
            0.04 * unit,
            fg,
            fill=bg if badge else None,
            align=PP_ALIGN.CENTER if badge else PP_ALIGN.LEFT,
        )
    label(
        slide,
        "Headline",
        draft["headline"],
        (pad, title_top, content, title_bottom - title_top),
        unit * (0.14 if layout == "type" else 0.10),
        fg,
        anchor=MSO_ANCHOR.BOTTOM if layout == "overlay" else MSO_ANCHOR.MIDDLE,
    )
    label(
        slide,
        "CTA",
        draft["cta"],
        (pad, footer, content * 0.44, cta_h),
        unit * 0.039,
        bg,
        fill=accent,
        align=PP_ALIGN.CENTER,
    )
    label(
        slide,
        "Destination",
        draft["host"],
        (pad + content * 0.49, footer, content * 0.51, cta_h),
        unit * 0.028,
        fg,
        align=PP_ALIGN.RIGHT,
    )
    slide.notes_slide.notes_text_frame.text = (
        f"{draft['revision']} · {part}/{len(draft['images'])}\n\n{draft['primary']}"
    )


def build_pptx(packet):
    """Return an in-memory deck. All slides in a PowerPoint file share a size."""
    validate_design(packet)
    sizes = {(d["width"], d["height"]) for d in packet["drafts"]}
    if len(sizes) != 1:
        raise ValueError("Use one size per presentation.")
    deck = Presentation()
    deck.slide_width, deck.slide_height = map(emu, sizes.pop())
    deck.core_properties.author = ""
    deck.core_properties.last_modified_by = ""
    deck.core_properties.comments = ""
    for draft in packet["drafts"]:
        for part, photo in enumerate(draft["images"], 1):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            page(slide, packet, draft, photo, part)
    output = BytesIO()
    deck.save(output)
    return output.getvalue()
