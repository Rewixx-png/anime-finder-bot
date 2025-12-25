import os
import cv2
import asyncio
import logging
import aiohttp
import numpy as np
from typing import List
from config import TEMP_DIR

logger = logging.getLogger(__name__)

async def download_file(file_url: str, destination: str):
    async with aiohttp.ClientSession() as session:
        async with session.get(file_url) as response:
            if response.status == 200:
                with open(destination, 'wb') as f:
                    while True:
                        chunk = await response.content.read(1024)
                        if not chunk:
                            break
                        f.write(chunk)
            else:
                logger.error(f"Failed to download file: {response.status}")
                raise Exception(f"Download failed with status {response.status}")

# --- ИНСТРУМЕНТЫ ОБРАБОТКИ ---

def remove_black_borders(image_path: str) -> str:
    """Smart Crop: Убирает черные полосы."""
    img = cv2.imread(image_path)
    if img is None: return image_path
    
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 15, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours: return image_path

    c = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(c)
    
    # Если область слишком маленькая (<10% от картинки), считаем что кроп не удался
    h_img, w_img = img.shape[:2]
    if w < w_img * 0.1 or h < h_img * 0.1:
        return image_path

    crop = img[y:y+h, x:x+w]
    
    base, ext = os.path.splitext(image_path)
    new_path = f"{base}_crop{ext}"
    cv2.imwrite(new_path, crop)
    return new_path

def apply_equalization(image_path: str) -> str:
    """
    Histogram Equalization: Спасает ОЧЕНЬ темные сцены (как в Fate).
    """
    img = cv2.imread(image_path)
    if img is None: return image_path
    
    # Работаем с яркостью в YUV
    img_yuv = cv2.cvtColor(img, cv2.COLOR_BGR2YUV)
    img_yuv[:,:,0] = cv2.equalizeHist(img_yuv[:,:,0])
    final = cv2.cvtColor(img_yuv, cv2.COLOR_YUV2BGR)
    
    base, ext = os.path.splitext(image_path)
    new_path = f"{base}_eq{ext}"
    cv2.imwrite(new_path, final)
    return new_path

async def generate_smart_variants(original_path: str) -> List[str]:
    """
    Генерирует умные варианты.
    ВАЖНО: Оригинал всегда идет первым!
    """
    variants = [original_path]
    
    # 1. Пробуем кропнуть (если есть рамки)
    cropped_path = await asyncio.to_thread(remove_black_borders, original_path)
    
    base_for_filter = original_path
    if cropped_path != original_path:
        variants.append(cropped_path)
        base_for_filter = cropped_path # Дальше работаем с кропнутой версией
    
    # 2. Пробуем высветлить (Эквализация) - для темных эдитов
    eq_path = await asyncio.to_thread(apply_equalization, base_for_filter)
    if eq_path != base_for_filter:
        variants.append(eq_path)
        
    return variants

# --- ВИДЕО УТИЛИТЫ ---

def extract_frames_sync(video_path: str, output_prefix: str) -> List[str]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError("Could not open video file")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    generated_files = []

    # Берем 3 кадра, но качественно
    percentages = [0.15, 0.50, 0.85]
    if total_frames < 10: percentages = [0.0]

    for idx, pct in enumerate(percentages):
        frame_idx = int(total_frames * pct)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        success, image = cap.read()
        if success:
            out_path = f"{output_prefix}_{idx}.jpg"
            cv2.imwrite(out_path, image, [cv2.IMWRITE_JPEG_QUALITY, 95])
            generated_files.append(out_path)
            
    cap.release()
    return generated_files

async def get_frames_from_video(video_path: str) -> List[str]:
    filename = os.path.basename(video_path)
    base_name = os.path.splitext(filename)[0]
    output_prefix = os.path.join(TEMP_DIR, base_name)
    return await asyncio.to_thread(extract_frames_sync, video_path, output_prefix)

async def cleanup_files(*file_paths):
    for item in file_paths:
        if isinstance(item, list):
            for path in item:
                await cleanup_file_single(path)
        else:
            await cleanup_file_single(item)

async def cleanup_file_single(path: str):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception as e:
        logger.error(f"Error deleting file {path}: {e}")
