import os
from typing import List
from pydantic import BaseModel, Field
from google import genai
from google.genai import types


class TeamStanding(BaseModel):
    rank: int = Field(..., description="Final rank sorted by total_points desc, then kills desc")
    team_name: str
    wwcd: int = Field(0, description="Number of 1st-place finishes (Winner Winner Chicken Dinner)")
    placement_points: int
    kill_points: int
    total_points: int


class CompiledStandings(BaseModel):
    standings: List[TeamStanding]
    notes: str = Field("", description="Any anomalies or missing slots detected")


class GeminiMatchParser:
    def __init__(self) -> None:
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.model = "gemini-3.8-flash"

    async def compile_results(
        self,
        slot_list_text: str,
        slot_images: list[tuple[bytes, str]],
        lobby_info: str,
        result_text: str,
        result_images: list[tuple[bytes, str]],
    ) -> CompiledStandings:
        prompt = (
            "You are an esports match official compiling a battle royale points table.\n"
            "Cross-reference the Slot List, Lobby Access details, and Match Result screenshots/text.\n"
            "Rules:\n"
            "1. Match player/team names from results to the official Slot List names.\n"
            "2. Aggregate WWCD (1st place wins), placement_points, kill_points, and total_points "
            "across all provided result inputs.\n"
            "3. Sort standings by total_points DESC, then wwcd DESC, then kill_points DESC.\n"
            "4. Assign sequential ranks starting at 1.\n\n"
            f"--- SLOT LIST TEXT ---\n{slot_list_text or 'See attached slot images'}\n\n"
            f"--- LOBBY ACCESS / METADATA ---\n{lobby_info or 'None'}\n\n"
            f"--- RESULT TEXT ---\n{result_text or 'See attached result images'}\n"
        )

        contents: list = [prompt]
        for img_bytes, mime_type in slot_images + result_images:
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type=mime_type))

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CompiledStandings,
                temperature=0.1,
            ),
        )
        return CompiledStandings.model_validate_json(response.text)
