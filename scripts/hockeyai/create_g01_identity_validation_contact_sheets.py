import math
from pathlib import Path

from PIL import Image, ImageDraw

BASE = Path(
    "local_artifacts/flohockey/"
    "swiss_nl_2026_finals/G01/"
    "frames/P1_experiment_06d_300_330"
)

TRACKING = Path(
    "local_artifacts/hockeyai_test/"
    "swiss_nl_2026_finals/G01/"
    "experiment_06/stage_6d/"
    "camera_cut_aware_baseline/"
    "annotated_frames"
)


OUTPUT = Path(
    "local_artifacts/hockeyai_test/"
    "swiss_nl_2026_finals/G01/"
    "experiment_06/stage_6d/"
    "identity_validation/goalie_transition_0558_0580"
)

FRAMES = list(range(560, 581))

COLS = 4
WIDTH = 640
HEIGHT = 360
LABEL_HEIGHT = 40

ROWS = math.ceil(len(FRAMES) / COLS)

if OUTPUT.exists():
    raise FileExistsError(f"Output directory already exists: {OUTPUT}")

# Validate inputs before creating output.
for frame in FRAMES:
    filename = f"frame_{frame:04d}.jpg"

    for directory in (BASE, TRACKING):
        if not (directory / filename).is_file():
            raise FileNotFoundError(directory / filename)

OUTPUT.mkdir(parents=True)

for label, directory in [
    ("original", BASE),
    ("tracking", TRACKING),
]:
    sheet = Image.new(
        "RGB",
        (
            COLS * WIDTH,
            ROWS * (HEIGHT + LABEL_HEIGHT),
        ),
        "white",
    )

    draw = ImageDraw.Draw(sheet)

    for index, frame in enumerate(FRAMES):
        path = directory / f"frame_{frame:04d}.jpg"

        with Image.open(path) as source:
            image = source.convert("RGB")
            image = image.resize(
                (WIDTH, HEIGHT),
                Image.Resampling.LANCZOS,
            )

        x = (index % COLS) * WIDTH
        y = (index // COLS) * (HEIGHT + LABEL_HEIGHT)

        sheet.paste(image, (x, y))

        draw.text(
            (x + 10, y + HEIGHT + 10),
            f"Frame {frame:04d} | t={frame / 25:.2f}s",
            fill="black",
        )

    output_path = OUTPUT / f"segment_c_{label}_contact_sheet.jpg"

    sheet.save(output_path, quality=95)

    print("Saved:", output_path)

print("\nExperiment 06D4 contact sheets generated.")
print("Original source images unchanged.")
print("Stage 6D3 tracking outputs unchanged.")
