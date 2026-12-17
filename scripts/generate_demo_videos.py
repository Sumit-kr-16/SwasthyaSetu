"""Generate smooth 24 FPS animated first-aid demonstration MP4s and WebVTT captions."""

from __future__ import annotations

import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path("ui/static/demos")
WIDTH, HEIGHT = 800, 450
FPS = 24
SEC_PER_STEP = 4
FRAMES_PER_STEP = FPS * SEC_PER_STEP

DEMOS: dict[str, dict] = {
    "superficial_abrasion_cut": {
        "title": "Minor Cut & Scrape — Home First Aid",
        "steps": [
            ("Step 1 of 4", "Wash Hands First", "Wash hands thoroughly with soap and clean water before touching the cut.", "#0F4C5C", "wash"),
            ("Step 2 of 4", "Rinse Under Running Water", "Flush dirt and debris under cool or lukewarm running water for 3-5 minutes.", "#2D6A4F", "water"),
            ("Step 3 of 4", "Clean Gently Around Edges", "Use mild soap around the skin. Avoid harsh alcohol or peroxide inside tissue.", "#0F4C5C", "clean"),
            ("Step 4 of 4", "Protect & Keep Moist", "Pat dry with clean cloth; apply plain petrolatum and a sterile bandage.", "#2D6A4F", "bandage"),
        ],
    },
    "thermal_or_chemical_burn": {
        "title": "Burns & Scalds — Immediate First Aid",
        "steps": [
            ("Step 1 of 4", "Stop Heat or Chemical Source", "Move safely away from heat or flush chemical exposure right away.", "#B45309", "alert"),
            ("Step 2 of 4", "Cool Running Water (20 Min)", "Hold under cool (not ice-cold) running water for at least 20 minutes.", "#0F4C5C", "water_timer"),
            ("Step 3 of 4", "Remove Tight Items Gently", "Remove rings or watches before swelling starts. Do NOT peel stuck cloth.", "#0F4C5C", "clean"),
            ("Step 4 of 4", "Cover Loosely (No Ice/Butter)", "Cover with clean non-fluffy wrap. Never apply ice, butter, or toothpaste.", "#2D6A4F", "bandage"),
        ],
    },
    "allergic_or_infectious_rash": {
        "title": "Allergic & Contact Rash — Comfort Care",
        "steps": [
            ("Step 1 of 4", "Gentle Lukewarm Wash", "Wash affected skin with lukewarm water and mild fragrance-free soap.", "#0F4C5C", "wash"),
            ("Step 2 of 4", "Pat Dry Without Rubbing", "Gently pat dry with a soft clean towel; avoid scrubbing irritated skin.", "#2D6A4F", "clean"),
            ("Step 3 of 4", "Cool Damp Compress (10-15m)", "Apply a cool damp cloth for 10-15 minutes to calm itching and redness.", "#0F4C5C", "compress"),
            ("Step 4 of 4", "Loose Cotton & Watch Red Flags", "Wear loose cotton. Call 112 if facial/tongue swelling or breathing trouble.", "#B45309", "alert"),
        ],
    },
    "deep_laceration_active_bleeding": {
        "title": "Deep Cut & Active Bleeding — Stabilization",
        "steps": [
            ("Step 1 of 4", "Apply Firm Direct Pressure", "Press firmly and continuously over the wound using a sterile pad or clean cloth.", "#B91C1C", "pressure"),
            ("Step 2 of 4", "Stack Pads — Never Remove First", "If blood soaks through, place another clean pad on top and keep pressing.", "#B91C1C", "bandage"),
            ("Step 3 of 4", "Lie Down & Elevate Limb", "Keep the person lying down and raise the injured limb above heart level.", "#0F4C5C", "elevate"),
            ("Step 4 of 4", "Seek Emergency Care (112)", "Do not probe or remove embedded objects. Go to the nearest ER immediately.", "#B91C1C", "alert"),
        ],
    },
    "localized_bruising_swelling": {
        "title": "Bruising & Swelling — First Aid Care",
        "steps": [
            ("Step 1 of 4", "Rest the Injured Area", "Stop activity and avoid bearing weight or straining the bruised limb.", "#0F4C5C", "elevate"),
            ("Step 2 of 4", "Wrapped Cold Compress (15-20m)", "Wrap ice in a clean cloth and apply for 15-20 minutes. Never put ice on bare skin.", "#2D6A4F", "compress"),
            ("Step 3 of 4", "Elevate Above Heart Level", "Prop the injured area on a pillow above heart level while resting.", "#0F4C5C", "elevate"),
            ("Step 4 of 4", "Avoid Heat & Massage (48h)", "Skip hot packs or massage for 48 hours. See a doctor if unable to move joint.", "#B45309", "alert"),
        ],
    },
    "purulent_or_infected_wound": {
        "title": "Suspected Infected Wound — Safe Care",
        "steps": [
            ("Step 1 of 4", "Wash Hands Before & After", "Wash hands thoroughly with soap and water before touching any dressing.", "#0F4C5C", "wash"),
            ("Step 2 of 4", "Gentle Saline Cleansing", "Cleanse gently around the wound with sterile saline or clean water.", "#2D6A4F", "water"),
            ("Step 3 of 4", "Do NOT Squeeze or Pop Pus", "Never squeeze drainage at home; cover with a dry sterile non-stick dressing.", "#B45309", "bandage"),
            ("Step 4 of 4", "Monitor & See a Physician", "Seek urgent care for spreading red streaks, warmth, fever, or worsening pain.", "#B91C1C", "alert"),
        ],
    },
}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


FONT_BRAND = _load_font(19, bold=True)
FONT_BADGE = _load_font(16, bold=True)
FONT_HEAD = _load_font(28, bold=True)
FONT_BODY = _load_font(20, bold=False)
FONT_FOOT = _load_font(15, bold=False)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_animation(draw: ImageDraw.ImageDraw, anim: str, accent: str, t: float) -> None:
    """Draw a smooth animated clinical illustration inside box (520, 118, 745, 355)."""
    bx1, by1, bx2, by2 = 520, 118, 745, 355
    cx, cy = (bx1 + bx2) // 2, (by1 + by2) // 2
    draw.rounded_rectangle([(bx1, by1), (bx2, by2)], radius=12, fill="#F1EFE9", outline="#D6D3CD", width=2)

    pulse = 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2)

    if anim in ("water", "water_timer"):
        # Skin surface at bottom + falling water droplets
        draw.rounded_rectangle([(bx1 + 25, by2 - 58), (bx2 - 25, by2 - 26)], radius=14, fill="#E7C5A8", outline="#C69C72", width=2)
        for i in range(5):
            px = bx1 + 52 + i * 30
            phase = (t * 1.8 + i * 0.22) % 1.0
            py = by1 + 35 + int(phase * 125)
            draw.ellipse([(px - 6, py - 9), (px + 6, py + 9)], fill="#0284C7")
        if anim == "water_timer":
            # Animated 20-min countdown ring
            r = 26
            tx, ty = bx2 - 42, by1 + 42
            draw.ellipse([(tx - r, ty - r), (tx + r, ty + r)], fill="#FFFFFF", outline="#D6D3CD", width=3)
            draw.arc([(tx - r, ty - r), (tx + r, ty + r)], start=-90, end=-90 + int(360 * t), fill=accent, width=4)
            draw.text((tx - 16, ty - 10), "20m", fill="#0F4C5C", font=FONT_BADGE)

    elif anim == "wash":
        # Animated soap bubbles rising gently
        draw.rounded_rectangle([(bx1 + 45, cy - 10), (bx2 - 45, cy + 40)], radius=18, fill="#E7C5A8", outline="#C69C72", width=2)
        for i in range(6):
            bx = bx1 + 48 + i * 26
            by = cy - 10 - int(((t * 1.4 + i * 0.18) % 1.0) * 65)
            rad = 9 + (i % 3) * 3
            draw.ellipse([(bx - rad, by - rad), (bx + rad, by + rad)], fill="#E0F2FE", outline="#0284C7", width=2)

    elif anim == "clean":
        # Sweeping clean swab motion across skin
        draw.rounded_rectangle([(bx1 + 30, by2 - 64), (bx2 - 30, by2 - 30)], radius=14, fill="#E7C5A8", outline="#C69C72", width=2)
        swab_x = cx + int(math.sin(t * 2 * math.pi * 1.5) * 48)
        draw.rounded_rectangle([(swab_x - 28, by2 - 96), (swab_x + 28, by2 - 64)], radius=8, fill="#FFFFFF", outline="#0F4C5C", width=2)
        draw.line([(swab_x, by1 + 36), (swab_x, by2 - 96)], fill="#0F4C5C", width=4)

    elif anim == "bandage":
        # Animated sterile bandage descending onto skin
        draw.rounded_rectangle([(bx1 + 25, by2 - 62), (bx2 - 25, by2 - 28)], radius=14, fill="#E7C5A8", outline="#C69C72", width=2)
        drop = min(1.0, t * 1.6)
        band_y = int((by1 + 40) * (1 - drop) + (by2 - 80) * drop)
        draw.rounded_rectangle([(cx - 64, band_y), (cx + 64, band_y + 34)], radius=10, fill="#FFFFFF", outline="#2D6A4F", width=3)
        draw.rectangle([(cx - 18, band_y + 6), (cx + 18, band_y + 28)], fill="#ECFDF5", outline="#2D6A4F", width=1)

    elif anim == "compress":
        # Gentle pulsing cool compress pad
        draw.rounded_rectangle([(bx1 + 25, by2 - 62), (bx2 - 25, by2 - 28)], radius=14, fill="#E7C5A8", outline="#C69C72", width=2)
        offset = int(pulse * 12)
        draw.rounded_rectangle([(cx - 56, cy - 26 + offset), (cx + 56, cy + 28 + offset)], radius=12, fill="#BAE6FD", outline="#0F4C5C", width=3)
        draw.text((cx - 32, cy - 6 + offset), "COOL", fill="#0F4C5C", font=FONT_BADGE)

    elif anim == "pressure":
        # Firm downward pressure arrows pressing gauze pad
        draw.rounded_rectangle([(bx1 + 25, by2 - 58), (bx2 - 25, by2 - 26)], radius=14, fill="#E7C5A8", outline="#C69C72", width=2)
        draw.rounded_rectangle([(cx - 48, by2 - 84), (cx + 48, by2 - 58)], radius=6, fill="#FFFFFF", outline="#B91C1C", width=2)
        arrow_y = by1 + 35 + int(pulse * 22)
        draw.line([(cx, arrow_y), (cx, arrow_y + 44)], fill="#B91C1C", width=6)
        draw.polygon([(cx - 14, arrow_y + 34), (cx + 14, arrow_y + 34), (cx, arrow_y + 54)], fill="#B91C1C")

    elif anim == "elevate":
        # Limb elevating smoothly above baseline
        angle_offset = int(pulse * 24)
        draw.line([(bx1 + 30, by2 - 36), (bx2 - 30, by2 - 36)], fill="#9CA3AF", width=2)
        draw.line([(bx1 + 44, by2 - 42), (bx2 - 44, cy - 12 - angle_offset)], fill="#E7C5A8", width=20)
        draw.polygon([(cx - 12, by1 + 44 - angle_offset // 2), (cx + 12, by1 + 44 - angle_offset // 2), (cx, by1 + 22 - angle_offset // 2)], fill="#2D6A4F")

    else:  # alert
        # Pulsing clinical warning ring
        r = 40 + int(pulse * 10)
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill="#FEF2F2", outline=accent, width=4)
        draw.rectangle([(cx - 4, cy - 22), (cx + 4, cy + 8)], fill=accent)
        draw.ellipse([(cx - 5, cy + 14), (cx + 5, cy + 24)], fill=accent)


def _render_frame(title: str, step_badge: str, heading: str, body: str, accent: str, anim: str, step_idx: int, t: float) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), "#F8F7F4")
    draw = ImageDraw.Draw(img)

    # Top clinical header bar
    draw.rectangle([(0, 0), (WIDTH, 62)], fill="#0F4C5C")
    draw.text((26, 18), f"SwasthyaSetu  |  {title}", fill="#FFFFFF", font=FONT_BRAND)

    # Outer card
    draw.rounded_rectangle([(24, 84), (WIDTH - 24, HEIGHT - 46)], radius=14, fill="#FFFFFF", outline="#D6D3CD", width=2)

    # Step badge
    draw.rounded_rectangle([(46, 110), (188, 144)], radius=16, fill=accent)
    draw.text((64, 116), step_badge, fill="#FFFFFF", font=FONT_BADGE)

    # Step heading (left column)
    head_lines = _wrap_text(draw, heading, FONT_HEAD, 435)
    hy = 164
    for hl in head_lines:
        draw.text((46, hy), hl, fill="#111827", font=FONT_HEAD)
        hy += 34

    # Body text (left column)
    body_lines = _wrap_text(draw, body, FONT_BODY, 435)
    by = hy + 12
    for bl in body_lines:
        draw.text((46, by), bl, fill="#374151", font=FONT_BODY)
        by += 29

    # Animated visual demonstration (right column)
    _draw_animation(draw, anim, accent, t)

    # Smooth progress bar along bottom of card
    bar_x1, bar_x2, bar_y = 46, WIDTH - 46, HEIGHT - 66
    overall_progress = (step_idx + t) / 4.0
    draw.rounded_rectangle([(bar_x1, bar_y), (bar_x2, bar_y + 8)], radius=4, fill="#E5E7EB")
    fill_x2 = max(bar_x1 + 8, int(bar_x1 + (bar_x2 - bar_x1) * overall_progress))
    draw.rounded_rectangle([(bar_x1, bar_y), (fill_x2, bar_y + 8)], radius=4, fill=accent)

    # Footer
    draw.text((26, HEIGHT - 32), "Red Cross & WHO First-Aid Guidance  •  Not a substitute for emergency medical care", fill="#4B5563", font=FONT_FOOT)
    return img


def _write_vtt(path: Path, steps: list[tuple[str, str, str, str, str]]) -> None:
    lines = ["WEBVTT", ""]
    for idx, (badge, heading, body, _, _) in enumerate(steps):
        start_s = idx * SEC_PER_STEP
        end_s = (idx + 1) * SEC_PER_STEP
        lines.append(f"00:00:{start_s:02d}.000 --> 00:00:{end_s:02d}.000")
        lines.append(f"{badge}: {heading} — {body}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def generate_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH.")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        for category, spec in DEMOS.items():
            frame_num = 0
            for step_idx, (badge, heading, body, accent, anim) in enumerate(spec["steps"]):
                for f in range(FRAMES_PER_STEP):
                    t = f / float(FRAMES_PER_STEP - 1)
                    frame = _render_frame(spec["title"], badge, heading, body, accent, anim, step_idx, t)
                    frame.save(tmp_path / f"{category}_{frame_num:04d}.png")
                    frame_num += 1

            mp4_out = OUT_DIR / f"{category}.mp4"
            cmd = [
                ffmpeg_bin,
                "-y",
                "-framerate",
                str(FPS),
                "-i",
                str(tmp_path / f"{category}_%04d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(mp4_out),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _write_vtt(OUT_DIR / f"{category}.vtt", spec["steps"])
            print(f"Generated animated {mp4_out} ({mp4_out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    generate_all()
