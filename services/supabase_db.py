import os
import asyncio
from typing import Any
from supabase import create_client, Client


class SupabaseService:
    def __init__(self) -> None:
        self.client: Client = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_KEY"],
        )

    async def save_results(
        self,
        tournament_name: str,
        group_round_name: str,
        round_name: str,
        qualifying_teams: int,
        standings: list[dict[str, Any]],
        created_by: int,
    ) -> dict[str, Any]:
        payload = {
            "tournament_name": tournament_name,
            "group_round_name": group_round_name,
            "round_name": round_name,
            "qualifying_teams": qualifying_teams,
            "standings": standings,
            "created_by": created_by,
        }

        def _insert():
            res = self.client.table("match_results").insert(payload).execute()
            return res.data[0]

        return await asyncio.to_thread(_insert)

    async def get_result_by_id(self, record_id: str) -> dict[str, Any] | None:
        def _fetch():
            res = (
                self.client.table("match_results")
                .select("*")
                .eq("id", record_id)
                .limit(1)
                .execute()
            )
            return res.data[0] if res.data else None

        return await asyncio.to_thread(_fetch)

    async def get_recent_results(self, limit: int = 10) -> list[dict[str, Any]]:
        def _fetch():
            res = (
                self.client.table("match_results")
                .select("id, tournament_name, group_round_name, round_name, created_at")
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )
            return res.data or []

        return await asyncio.to_thread(_fetch)
