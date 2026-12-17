"""Generate crisp, clinical-grade step-by-step first-aid demo MP4s and WebVTT captions."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path("ui/static/demos")
WIDTH, HEIGHT = 800, 450
FPS = 1

DEMOS: dict[str, dict] = {
    "superficial_abrasion_cut": {
        "title": "Minor Cut & Scrape — Home First Aid",
        "steps": [
            ("Step 1 of 4", "Wash Hands First", "Wash hands thoroughly with soap and clean water before touching the cut.", "#0F4C5C"),
            ("Step 2 of 4", "Rinse Under Running Water", "Flush dirt and debris under cool or lukewarm running water for 3–5 minutes.", "#2D6A4F"),
            ("Step 3 of 4", "Clean Gently Around Edges", "Use mild soap around the skin. Avoid harsh alcohol or peroxide inside tissue.", "#0F4C5C"),
            ("Step 4 of 4", "Protect & Keep Moist", "Pat dry with clean cloth; apply plain petrolatum and a sterile bandage.", "#2D6A4F"),
        ],
    },
    "thermal_or_chemical_burn": {
        "title": "Burns & Scalds — Immediate First Aid",
        "steps": [
            ("Step 1 of 4", "Stop Heat or Chemical Source", "Move safely away from heat or flush chemical exposure right away.", "#B45309"),
            ("Step 2 of 4", "Cool Running Water (20 Min)", "Hold under cool (not ice-cold) running water for at least 20 minutes.", "#0F4C5C"),
            ("Step 3 of 4", "Remove Tight Items Gently", "Remove rings or watches before swelling starts. Do NOT peel stuck cloth.", "#0F4C5C"),
            ("Step 4 of 4", "Cover Loosely (No Ice/Butter)", "Cover with clean non-fluffy wrap. Never apply ice, butter, or toothpaste.", "#2D6A4F"),
        ],
    },
    "allergic_or_infectious_rash": {
        "title": "Allergic & Contact Rash — Comfort Care",
        "steps": [
            ("Step 1 of 4", "Gentle Lukewarm Wash", "Wash affected skin with lukewarm water and mild fragrance-free soap.", "#0F4C5C"),
            ("Step 2 of 4", "Pat Dry Without Rubbing", "Gently pat dry with a soft clean towel; avoid scrubbing irritated skin.", "#2D6A4F"),
            ("Step 3 of 4", "Cool Damp Compress (10–15m)", "Apply a cool damp cloth for 10–15 minutes to calm itching and redness.", "#0F4C5C"),
            ("Step 4 of 4", "Loose Cotton & Watch Red Flags", "Wear loose cotton. Call 112 if facial/tongue swelling or breathing trouble.", "#B45309"),
        ],
    },
    "deep_laceration_active_bleeding": {
        "title": "Deep Cut & Active Bleeding — Stabilization",
        "steps": [
            ("Step 1 of 4", "Apply Firm Direct Pressure", "Press firmly and continuously over the wound using a sterile pad or clean cloth.", "#B91C1C"),
            ("Step 2 of 4", "Stack Pads — Never Remove First", "If blood soaks through, place another clean pad on top and keep pressing.", "#B91C1C"),
            ("Step 3 of 4", "Lie Down & Elevate Limb", "Keep the person lying down and raise the injured limb above heart level.", "#0F4C5C"),
            ("Step 4 of 4", "Seek Emergency Care (112)", "Do not probe or remove embedded objects. Go to the nearest ER immediately.", "#B91C1C"),
        ],
    },
    "localized_bruising_swelling": {
        "title": "Bruising & Swelling — First Aid Care",
        "steps": [
            ("Step 1 of 4", "Rest the Injured Area", "Stop activity and avoid bearing weight or straining the bruised limb.", "#0F4C5C"),
            ("Step 2 of 4", "Wrapped Cold Compress (15–20m)", "Wrap ice in a clean cloth and apply for 15–20 minutes. Never put ice on bare skin.", "#2D6A4F"),
            ("Step 3 of 4", "Elevate Above Heart Level", "Prop the injured area on a pillow above heart level while resting.", "#0F4C5C"),
            ("Step 4 of 4", "Avoid Heat & Massage (48h)", "Skip hot packs or massage for 48 hours. See a doctor if unable to move joint.", "#B45309"),
        ],
    },
    "purulent_or_infected_wound": {
        "title": "Suspected Infected Wound — Safe Care",
        "steps": [
            ("Step 1 of 4", "Wash Hands Before & After", "Wash hands thoroughly with soap and water before touching any dressing.", "#0F4C5C"),
            ("Step 2 of 4", "Gentle Saline Cleansing", "Cleanse gently around the wound with sterile saline or clean water.", "#2D6A4F"),
            ("Step 3 of 4", "Do NOT Squeeze or Pop Pus", "Never squeeze drainage at home; cover with a dry sterile non-stick dressing.", "#B45309"),
            ("Step 4 of 4", "Monitor & See a Physician", "Seek urgent care for spreading red streaks, warmth, fever, or worsening pain.", "#B91C1C"),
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


def _render_slide(title: str, step_badge: str, heading: str, body: str, accent: str, step_idx: int) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), "#F8F7F4")
    draw = ImageDraw.Draw(img)

    font_brand = _load_font(20, bold=True)
    font_badge = _load_font(18, bold=True)
    font_heading = _load_font(34, bold=True)
    font_body = _load_font(24, bold=False)
    font_foot = _load_font(16, bold=False)

    # Top clinical header bar
    draw.rectangle([(0, 0), (WIDTH, 68)], fill="#0F4C5C")
    draw.text((28, 20), f"SwasthyaSetu  |  {title}", fill="#FFFFFF", font=font_brand)

    # Card container
    draw.rounded_rectangle([(28, 92), (WIDTH - 28, HEIGHT - 54)], radius=14, fill="#FFFFFF", outline="#D6D3CD", width=2)

    # Step badge
    draw.rounded_rectangle([(54, 118), (204, 156)], radius=18, fill=accent)
    draw.text((74, 125), step_badge, fill="#FFFFFF", font=font_badge)

    # Progress dots on top-right of card
    for i in range(4):
        cx = WIDTH - 140 + i * 24
        cy = 137
        fill_col = accent if i <= step_idx else "#D6D3CD"
        draw.ellipse([(cx - 7, cy - 7), (cx + 7, cy + 7)], fill=fill_col)

    # Step heading
    draw.text((54, 180), heading, fill="#111827", font=font_heading)

    # Wrapped body text
    lines = _wrap_text(draw, body, font_body, WIDTH - 120)
    y = 242
    for line in lines:
        draw.text((54, y), line, fill="#374151", font=font_body)
        y += 36

    # Footer bar
    draw.text((28, HEIGHT - 36), "Red Cross & WHO First-Aid Guidance  •  Not a substitute for emergency medical care", fill="#4B5563", font=font_foot)
    return img


def _write_vtt(path: Path, steps: list[tuple[str, str, str, str]], sec_per_step: int = 4) -> None:
    lines = ["WEBVTT", ""]
    for idx, (badge, heading, body, _) in enumerate(steps):
        start_s = idx * sec_per_step
        end_s = (idx + 1) * sec_per_step
        lines.append(f"00:00:{start_s:02d}.000 --> 00:00:{end_s:02d}.000")
        lines.append(f"{badge}: {heading} — {body}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def generate_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found in PATH.")

    sec_per_step = 4
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        for category, spec in DEMOS.items():
            for idx, (badge, heading, body, accent) in enumerate(spec["steps"]):
                slide = _render_slide(spec["title"], badge, heading, body, accent, idx)
                slide.save(tmp_path / f"{category}_{idx:02d}.png")

            mp4_out = OUT_DIR / f"{category}.mp4"
            cmd = [
                ffmpeg_bin,
                "-y",
                "-framerate",
                f"1/{sec_per_step}",
                "-i",
                str(tmp_path / f"{category}_%02d.png"),
                "-c:v",
                "libx264",
                "-r",
                "24",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(mp4_out),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _write_vtt(OUT_DIR / f"{category}.vtt", spec["steps"], sec_per_step=sec_per_step)
            print(f"Generated {mp4_out} ({mp4_out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    generate_all()
