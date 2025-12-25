import os
import uuid
import logging
import asyncio
from aiogram import Router, F, Bot
from aiogram.types import Message

# Импорты из корня (работают, так как запускаем main.py из корня)
from config import TEMP_DIR
from utils import get_frames_from_video, cleanup_files, generate_smart_variants
from services import TraceMoeService

router = Router()
logger = logging.getLogger(__name__)

async def smart_search_cascade(variants: list, status_msg: Message) -> dict:
    """
    Умный каскадный поиск.
    Перебирает варианты обработки, следит за лимитами API и возвращает лучший результат.
    """
    best_match = None
    best_sim = 0.0
    
    total = len(variants)
    
    for i, path in enumerate(variants):
        filter_name = "Оригинал"
        if "eq" in path: filter_name = "Усиление света"
        elif "crop" in path: filter_name = "Smart Crop"
        elif "hsv" in path: filter_name = "HSV Value"
        
        await status_msg.edit_text(f"📡 <b>Анализ {i+1}/{total}:</b> {filter_name}...")
        
        try:
            res = await TraceMoeService.search_anime(path)
            
            # Обработка лимитов (429)
            if "error" in res:
                error_str = str(res.get("error")).lower()
                if "429" in error_str or "limit" in error_str:
                    await status_msg.edit_text("⏳ <b>Слишком много запросов... Пауза 5 сек...</b>")
                    await asyncio.sleep(5)
                    res = await TraceMoeService.search_anime(path)
            
            if "result" in res and res["result"]:
                top = res["result"][0]
                sim = top.get("similarity", 0)
                
                if sim > best_sim:
                    best_sim = sim
                    best_match = res
                
                # Ранний выход, если точность высокая
                if sim > 0.87:
                    await status_msg.edit_text(f"✅ <b>Найдено! ({filter_name})</b>")
                    return best_match
                    
        except Exception as e:
            logger.error(f"Error on {path}: {e}")
        
        # Пауза между запросами (Guest mode)
        await asyncio.sleep(1.5)

    return best_match

@router.message(F.photo)
async def handle_photo(message: Message, bot: Bot):
    status_msg = await message.reply("📸 <b>Сканирую...</b>")
    photo = message.photo[-1]
    original_path = os.path.join(TEMP_DIR, f"{uuid.uuid4()}.jpg")
    all_files = [original_path]

    try:
        await bot.download(photo, destination=original_path)
        
        variants = await generate_smart_variants(original_path)
        all_files.extend(variants)
        
        result = await smart_search_cascade(variants, status_msg)
        
        if not result:
            await status_msg.edit_text("❌ Аниме не найдено.")
        else:
            text, video = await TraceMoeService.format_final_response(result)
            await status_msg.delete()
            if video:
                await message.reply_video(video=video, caption=text, parse_mode="HTML")
            else:
                await message.reply(text, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Photo error: {e}", exc_info=True)
        await status_msg.edit_text("❌ Ошибка.")
    finally:
        await cleanup_files(all_files)

@router.message(F.video | F.animation | F.document)
async def handle_video(message: Message, bot: Bot):
    if message.document and not (message.document.mime_type or "").startswith('video/'):
        return 
            
    status_msg = await message.reply("📥 <b>Обработка видео...</b>")
    
    video_obj = message.video or message.animation or message.document
    original_name = getattr(video_obj, 'file_name', None) or 'video.mp4'
    ext = os.path.splitext(original_name)[1] or ".mp4"
    video_path = os.path.join(TEMP_DIR, f"{uuid.uuid4()}_vid{ext}")
    all_temp_files = [video_path]

    try:
        file = await bot.get_file(video_obj.file_id)
        await bot.download_file(file.file_path, destination=video_path)
        
        await status_msg.edit_text("🎞 <b>Выбор кадров...</b>")
        raw_frames = await get_frames_from_video(video_path)
        all_temp_files.extend(raw_frames)
        
        final_result = None
        
        for i, frame_path in enumerate(raw_frames):
            variants = await generate_smart_variants(frame_path)
            all_temp_files.extend(variants)
            
            await status_msg.edit_text(f"🎞 <b>Кадр {i+1}/{len(raw_frames)}...</b>")
            match = await smart_search_cascade(variants, status_msg)
            
            if match:
                sim = match["result"][0]["similarity"]
                if sim > 0.87:
                    final_result = match
                    break
                if final_result is None or sim > final_result["result"][0]["similarity"]:
                    final_result = match
        
        if not final_result:
            await status_msg.edit_text("🤷‍♂️ <b>Ничего не найдено.</b>\nВидео слишком изменено или это не аниме.")
        else:
            text, video_url = await TraceMoeService.format_final_response(final_result)
            await status_msg.delete()
            if video_url:
                await message.reply_video(video=video_url, caption=text, parse_mode="HTML")
            else:
                await message.reply(text, parse_mode="HTML")

    except Exception as e:
        logger.error(f"Video error: {e}", exc_info=True)
        await status_msg.edit_text("❌ Ошибка.")
    finally:
        await cleanup_files(all_temp_files)
