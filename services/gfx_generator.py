import io
from typing import Any
from PIL import Image, ImageDraw, ImageFont

# Unity Esports Palette
BG_NAVY = (7, 14, 32)
CARD_NAVY = (15, 29, 61)
CARD_QUAL = (18, 44, 78)
NEON_CYAN = (0, 245, 212)
NEON_GREEN = (57, 255, 20)
TEXT_WHITE = (242, 246, 255)
TEXT_MUTED = (148, 163, 196)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["DejaVuSans-Bold.ttf", "arialbd.ttf"] if bold else ["DejaVuSans.ttf", "arial.ttf"]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_points_table_gfx(
    tournament_name: str,
    group_round_name: str,
    round_name: str,
    qualifying_teams: int,
    standings: list[dict[str, Any]],
) -> io.BytesIO:
    width = 1600
    header_h = 220
    row_h = 58
    footer_h = 80
    height = header_h + (len(standings) + 1) * row_h + footer_h

    img = Image.new("RGB", (width, height), BG_NAVY)
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, width, 10], fill=NEON_CYAN)

    f_title = _load_font(52, bold=True)
    f_sub = _load_font(28, bold=True)
    f_head = _load_font(24, bold=True)
    f_row = _load_font(24, bold=False)
    f_row_bold = _load_font(25, bold=True)
    f_foot = _load_font(20, bold=False)

    draw.text((80, 42), "UNITY ESPORTS // OVERALL STANDINGS", font=f_sub, fill=NEON_CYAN)
    draw.text((80, 86), tournament_name.upper(), font=f_title, fill=TEXT_WHITE)
    draw.text(
        (80, 154),
        f"{group_round_name.upper()}  •  {round_name.upper()}  •  TOP {qualifying_teams} QUALIFY",
        font=f_sub,
        fill=NEON_GREEN,
    )

    cols = {"rank": 100, "team": 230, "wwcd": 860, "place": 1020, "kills": 1200, "total": 1390}

    y = header_h
    draw.rounded_rectangle([60, y, width - 60, y + row_h - 8], radius=8, fill=NEON_CYAN)
    draw.text((cols["rank"], y + 12), "#", font=f_head, fill=BG_NAVY)
    draw.text((cols["team"], y + 12), "TEAM NAME", font=f_head, fill=BG_NAVY)
    draw.text((cols["wwcd"], y + 12), "WWCD", font=f_head, fill=BG_NAVY)
    draw.text((cols["place"], y + 12), "PLACE", font=f_head, fill=BG_NAVY)
    draw.text((cols["kills"], y + 12), "ELIMS", font=f_head, fill=BG_NAVY)
    draw.text((cols["total"], y + 12), "TOTAL", font=f_head, fill=BG_NAVY)

    for idx, team in enumerate(standings):
        y = header_h + (idx + 1) * row_h
        rank = team["rank"]
        qualified = rank <= qualifying_teams
        fill_color = CARD_QUAL if qualified else CARD_NAVY

        draw.rounded_rectangle([60, y, width - 60, y + row_h - 8], radius=8, fill=fill_color)

        if qualified:
            draw.rectangle([60, y, 70, y + row_h - 8], fill=NEON_GREEN)

        rank_color = NEON_GREEN if qualified else TEXT_MUTED
        draw.text((cols["rank"], y + 12), f"{rank:02d}", font=f_row_bold, fill=rank_color)
        draw.text((cols["team"], y + 12), str(team["team_name"])[:30], font=f_row_bold, fill=TEXT_WHITE)
        draw.text((cols["wwcd"], y + 12), str(team["wwcd"]), font=f_row, fill=TEXT_WHITE)
        draw.text((cols["place"], y + 12), str(team["placement_points"]), font=f_row, fill=TEXT_WHITE)
        draw.text((cols["kills"], y + 12), str(team["kill_points"]), font=f_row, fill=TEXT_WHITE)
        draw.text((cols["total"], y + 12), str(team["total_points"]), font=f_row_bold, fill=NEON_CYAN)

    draw.line([(60, height - 55), (width - 60, height - 55)], fill=(30, 50, 90), width=2)
    draw.text(
        (80, height - 42),
        "POWERED BY UNITY ESPORTS  |  GREEN BAR INDICATES QUALIFICATION ZONE",
        font=f_foot,
        fill=TEXT_MUTED,
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf
