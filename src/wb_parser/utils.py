"""Вспомогательные функции для парсера Wildberries."""

import json
import os
from typing import Dict, List, Optional, Any
import logging

from settings.base import IMAGE_URL_TEMPLATE

logger = logging.getLogger(__name__)


def setup_directories(data_dir: str, xlsx_dir: str, json_dir: str) -> None:
    """
    Создание необходимых директорий.

    Args:
        data_dir: Путь к основной директории данных
        xlsx_dir: Путь к директории для Excel файлов
        json_dir: Путь к директории для JSON файлов
    """
    os.makedirs(xlsx_dir, exist_ok=True)
    os.makedirs(json_dir, exist_ok=True)
    logger.info("Директории созданы: %s, %s", xlsx_dir, json_dir)


def save_json(data: Any, filepath: str) -> None:
    """
    Сохранение данных в JSON файл.

    Args:
        data: Данные для сохранения
        filepath: Путь к файлу
    """
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.debug("JSON сохранен: %s", filepath)


def extract_price_from_product(product: Dict) -> Optional[int]:
    """
    Извлечение цены из данных товара.

    Args:
        product: Данные товара из поискового API

    Returns:
        Цена в рублях или None
    """
    # Цена в размерах
    sizes = product.get('sizes', [])
    if sizes and len(sizes) > 0:
        price_info = sizes[0].get('price', {})
        for price_field in ['product', 'basic', 'total']:
            price_val = price_info.get(price_field)
            if price_val and price_val > 0:
                return price_val // 100

    # Запасные варианты
    price_u = product.get('priceU')
    if price_u and price_u > 0:
        return price_u // 100

    sale_price = product.get('salePriceU')
    if sale_price and sale_price > 0:
        return sale_price // 100

    return None


def extract_characteristics(details: Dict) -> Dict[str, str]:
    """
    Извлечение характеристик из детальной информации.

    Args:
        details: Детальные данные товара

    Returns:
        Словарь характеристик
    """
    characteristics = {}
    for opt in details.get('options', []):
        name = opt.get('name')
        value = opt.get('value')
        if name and value:
            characteristics[name] = value
    return characteristics


def extract_sizes(details: Dict) -> List[str]:
    """
    Извлечение размеров из детальной информации.

    Args:
        details: Детальные данные товара

    Returns:
        Список размеров
    """
    sizes = []
    if 'sizes_table' in details:
        for size_info in details['sizes_table'].get('values', []):
            size_name = size_info.get('tech_size')
            if size_name:
                sizes.append(size_name)
    return sizes


def generate_image_urls(article: int, basket: str, photo_count: int, max_photos: int = 3) -> List[str]:
    """
    Генерация URL изображений товара.

    Args:
        article: Артикул товара
        basket: Номер корзины
        photo_count: Общее количество фото
        max_photos: Максимальное количество фото для сохранения

    Returns:
        Список URL изображений
    """
    images = []
    vol = article // 100000
    part = article // 1000

    for i in range(1, min(photo_count + 1, max_photos + 1)):
        url = IMAGE_URL_TEMPLATE.format(
            basket=basket,
            vol=vol,
            part=part,
            article=article,
            image_num=i
        )
        images.append(url)

    return images

