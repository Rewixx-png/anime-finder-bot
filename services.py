import aiohttp
import logging
import asyncio
from typing import Dict, Any
from config import TRACE_MOE_KEY, TRACE_API_URL, ANILIST_API_URL

logger = logging.getLogger(__name__)

class AniListService:
    @staticmethod
    async def get_anime_info(anilist_id: int) -> Dict[str, Any]:
        """
        Запрашивает информацию об аниме через GraphQL API AniList.
        """
        query = """
        query ($id: Int) {
          Media (id: $id, type: ANIME) {
            title {
              romaji
              english
              native
            }
            genres
            averageScore
            siteUrl
            status
            episodes
          }
        }
        """
        variables = {"id": anilist_id}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(ANILIST_API_URL, json={'query': query, 'variables': variables}) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data.get("data", {}).get("Media", {})
                    else:
                        logger.error(f"AniList API error: {resp.status}")
                        return {}
        except Exception as e:
            logger.error(f"AniList request failed: {e}")
            return {}

class TraceMoeService:
    @staticmethod
    async def search_anime(image_path: str) -> Dict[str, Any]:
        """Отправляет одно изображение в Trace.moe."""
        headers = {}
        if TRACE_MOE_KEY:
            headers["x-trace-key"] = TRACE_MOE_KEY

        try:
            async with aiohttp.ClientSession() as session:
                with open(image_path, 'rb') as f:
                    data = aiohttp.FormData()
                    data.add_field('image', f)
                    params = {"cutBorders": "1"} 
                    
                    async with session.post(TRACE_API_URL, data=data, headers=headers, params=params) as resp:
                        if resp.status == 200:
                            result = await resp.json()
                            if result.get("error"):
                                return {"error": result["error"]}
                            return result
                        elif resp.status == 429:
                            return {"error": "Trace.moe limit reached (429)."}
                        else:
                            return {"error": f"API Error: {resp.status}"}
        except Exception as e:
            logger.error(f"TraceMoe request failed: {e}")
            return {"error": "Connection error"}

    @staticmethod
    async def format_final_response(trace_result: Dict[str, Any]) -> tuple[str, str]:
        """
        Формирует финальный ответ, обогащая его данными из AniList.
        """
        if not trace_result or "result" not in trace_result or not trace_result["result"]:
            return "❌ Аниме не найдено.", ""

        best_match = trace_result["result"][0]
        similarity = best_match.get("similarity", 0)
        
        episode = best_match.get("episode", "N/A")
        time_from = TraceMoeService._format_time(best_match.get("from", 0))
        video_url = best_match.get("video", "")
        anilist_id = best_match.get("anilist")
        
        anilist_data = {}
        if anilist_id:
            anilist_data = await AniListService.get_anime_info(anilist_id)

        title_romaji = anilist_data.get("title", {}).get("romaji", "Unknown")
        title_english = anilist_data.get("title", {}).get("english", "")
        genres = ", ".join(anilist_data.get("genres", []))
        score = anilist_data.get("averageScore", "N/A")
        site_url = anilist_data.get("siteUrl", f"https://anilist.co/anime/{anilist_id}")
        
        title_block = f"🇯🇵 <b>{title_romaji}</b>"
        if title_english:
            title_block += f"\n🇺🇸 <i>{title_english}</i>"

        warning = ""
        if similarity < 0.86:
            warning = "\n⚠️ <b>Низкая точность! Результат может быть неверным.</b>\n"

        text = (
            f"{title_block}\n\n"
            f"{warning}"
            f"⭐️ <b>Рейтинг:</b> {score}%\n"
            f"🎭 <b>Жанры:</b> {genres}\n"
            f"📼 <b>Эпизод:</b> {episode} (⏱ {time_from})\n"
            f"🎯 <b>Точность:</b> {similarity:.1%}\n\n"
            f"🔗 <a href='{site_url}'>Подробнее на AniList</a>"
        )
        
        return text, video_url

    @staticmethod
    def _format_time(seconds: float) -> str:
        m, s = divmod(int(seconds), 60)
        return f"{m:02d}:{s:02d}"
