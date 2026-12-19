from pathlib import Path
import cairosvg

root = Path(__file__).parent
images = root / "images"
for svg in images.glob("*.svg"):
    target = svg.with_suffix(".png")
    cairosvg.svg2png(url=str(svg), write_to=str(target), output_width=1000, output_height=620)
    print(f"Built {target.name}")
