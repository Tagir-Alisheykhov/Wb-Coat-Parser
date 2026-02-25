"""Базовые настройки проекта из переменных окружения."""

import os
from dotenv import load_dotenv

load_dotenv()

# URL для поиска товаров
SEARCH_URL = os.getenv('WB_SEARCH_URL')
if not SEARCH_URL:
    raise ValueError("WB_SEARCH_URL не найден в .env файле")

# URL для получения детальной информации о товаре
DETAIL_URL_TEMPLATE = os.getenv('WB_DETAIL_URL_TEMPLATE')
if not DETAIL_URL_TEMPLATE:
    raise ValueError("WB_DETAIL_URL_TEMPLATE не найден в .env файле")

# URL для изображений
IMAGE_URL_TEMPLATE = os.getenv('WB_IMAGE_URL_TEMPLATE')
if not IMAGE_URL_TEMPLATE:
    raise ValueError("WB_IMAGE_URL_TEMPLATE не найден в .env файле")

WORKING_BASKETS = ['01', '02', '03', '05', '07', '08', '09', '12']
WB_DEST = '-1255987'
