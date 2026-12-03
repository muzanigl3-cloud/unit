import io
from typing import Any
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


def generate_excel_bytes(
    tournament_name: str,
    group_round_name: str,
    round_name: str,
    qualifying_teams: int,
    standings: list[dict[str, Any]],
) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Points Table"

    navy_fill = PatternFill(start_color="0A1128", end_color="0A1128", fill_type="solid")
    qual_fill = PatternFill(start_color="E0FBF7", end_color="E0FBF7", fill_type="solid")
    header_font = Font(name="Calibri", size=12, bold=True, color="00F5D4")
    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True, color="0A1128")
    thin_border = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    ws.merge_cells("A1:G1")
    ws["A1"] = f"{tournament_name} | {group_round_name} - {round_name} (Top {qualifying_teams} Qualify)"
    ws["A1"].font = title_font
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    headers = ["Rank", "Team Name", "WWCD", "Placement Pts", "Kill Pts", "Total Pts", "Status"]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_idx)
        cell.font = header_font
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row_idx, team in enumerate(standings, start=3):
        rank = team["rank"]
        qualified = rank <= qualifying_teams
        row_values = [
            rank,
            team["team_name"],
            team["wwcd"],
            team["placement_points"],
            team["kill_points"],
            team["total_points"],
            "QUALIFIED" if qualified else "-",
        ]
        ws.append(row_values)
        for col_idx in range(1, len(row_values) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.border = thin_border
            cell.alignment = Alignment(
                horizontal="left" if col_idx == 2 else "center", vertical="center"
            )
            if qualified:
                cell.fill = qual_fill
                if col_idx in (1, 6, 7):
                    cell.font = bold_font

    col_widths = {"A": 8, "B": 28, "C": 10, "D": 15, "E": 12, "F": 12, "G": 14}
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
