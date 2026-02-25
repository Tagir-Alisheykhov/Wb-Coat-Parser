"""Парсер Wildberries для сбора данных о товарах по поисковому запросу."""

import json
import time
import logging
import pandas as pd
from typing import List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from src.wb_parser.utils import (
    setup_directories,
    save_json,
    extract_price_from_product,
    extract_characteristics,
    extract_sizes,
    generate_image_urls
)
from settings.base import (
    SEARCH_URL,
    DETAIL_URL_TEMPLATE,
    IMAGE_URL_TEMPLATE,
    WORKING_BASKETS,
    WB_DEST
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/parser.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class WildberriesParser:
    """Парсер для сбора данных с Wildberries."""

    # Константы из settings.base
    SEARCH_URL = SEARCH_URL
    DETAIL_URL_TEMPLATE = DETAIL_URL_TEMPLATE
    IMAGE_URL_TEMPLATE = IMAGE_URL_TEMPLATE
    WORKING_BASKETS = WORKING_BASKETS
    WB_DEST = WB_DEST

    DEFAULT_HEADERS = {
        "accept": "*/*",
        "accept-language": "ru,en;q=0.9",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "x-requested-with": "XMLHttpRequest",
        "cookie": "_wbauid=4194274281771953971; external-locale=ru; x_wbaas_token=1.1000.a7312cec60cb4b9e91bdec62798d1ae5.MHwxOTIuMTYyLjI1MC4xOTJ8TW96aWxsYS81LjAgKFdpbmRvd3MgTlQgMTAuMDsgV2luNjQ7IHg2NCkgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzE0NC4wLjAuMCBTYWZhcmkvNTM3LjM2IEVkZy8xNDQuMC4wLjB8MTc3MzE4MDU3NHxyZXVzYWJsZXwyfGV5Sm9ZWE5vSWpvaUluMD18MHwzfDE3NzI1NzU3NzR8MQ==.MEQCIDfNCfL40fhXY62VNeNLT8NDT1FqrWFkOhxF0B/fqMOnAiBwSJRUF3UDIoA+tQOpGyCc8sw8lbNpItZQVkwxeL+rNw==; _cp=1;"
    }

    def __init__(self, data_dir: str = "data"):
        """
        Инициализация парсера.
        
        Args:
            data_dir: Путь к директории для сохранения данных
        """
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)

        self.data_dir = data_dir
        self.xlsx_dir = f"{data_dir}/xlsx"
        self.json_dir = f"{data_dir}/json"

        setup_directories(data_dir, self.xlsx_dir, self.json_dir)

        self.basket_cache = {}
        logger.info("Парсер инициализирован")
        logger.debug("URL поиска: %s", self.SEARCH_URL)

    def search_products(self, query: str, max_pages: int = 2) -> List[Dict]:
        """
        Поиск товаров по запросу.
        
        Args:
            query: Поисковый запрос
            max_pages: Максимальное количество страниц для парсинга
            
        Returns:
            Список товаров из поисковой выдачи
        """
        all_products = []

        for page in range(1, max_pages + 1):
            params = {
                "ab_testing": "false",
                "appType": "1",
                "curr": "rub",
                "dest": self.WB_DEST,
                "query": query,
                "resultset": "catalog",
                "sort": "popular",
                "spp": "30",
                "page": str(page),
            }

            logger.info("Поиск страница %s", page)

            try:
                response = self.session.get(self.SEARCH_URL, params=params, timeout=10)

                if response.status_code == 200:
                    data = response.json()
                    products = data.get('products', [])
                    logger.info("Найдено товаров: %s", len(products))
                    all_products.extend(products)

                    if len(products) < 100:
                        logger.info("Достигнут конец выдачи")
                        break
                else:
                    logger.warning("Ошибка поиска. Статус: %s", response.status_code)
                    break

            except requests.exceptions.RequestException as error:
                logger.error("Ошибка при выполнении поиска: %s", error)
                break

            time.sleep(0.5)

        return all_products

    def _fetch_product_details(self, article: int) -> Optional[Dict]:
        """
        Получение детальной информации о товаре.
        
        Args:
            article: Артикул товара
            
        Returns:
            Детальные данные или None
        """
        vol = article // 100000
        part = article // 1000

        # Проверка кэша
        if article in self.basket_cache:
            basket = self.basket_cache[article]
            url = self.DETAIL_URL_TEMPLATE.format(
                basket=basket,
                vol=vol,
                part=part,
                article=article
            )
            try:
                response = self.session.get(url, timeout=3)
                if response.status_code == 200:
                    return response.json()
            except requests.exceptions.RequestException:
                pass

        # Перебор всех корзин
        for basket in self.WORKING_BASKETS:
            url = self.DETAIL_URL_TEMPLATE.format(
                basket=basket,
                vol=vol,
                part=part,
                article=article
            )
            try:
                response = self.session.get(url, timeout=2)
                if response.status_code == 200:
                    self.basket_cache[article] = basket
                    return response.json()
            except requests.exceptions.RequestException:
                continue

        return None

    def get_product_details_batch(self, articles: List[int]) -> Dict[int, Optional[Dict]]:
        """
        Пакетное получение деталей товаров.

        Args:
            articles: Список артикулов

        Returns:
            Словарь с детальными данными по каждому артикулу
        """
        results = {}

        def fetch_one(article: int):
            """Вспомогательная функция для одного запроса."""
            return article, self._fetch_product_details(article)

        logger.info("Параллельное получение деталей для %s товаров", len(articles))

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(fetch_one, article) for article in articles]
            for future in as_completed(futures):
                article, details = future.result()
                results[article] = details

        return results

    def extract_product_info(self, search_data: Dict, details: Optional[Dict]) -> Dict:
        """
        Формирование итоговой информации о товаре по ТЗ.

        Args:
            search_data: Данные из поискового API
            details: Детальные данные из карточки товара

        Returns:
            Словарь с данными для Excel
        """
        article = search_data.get('id')
        price = extract_price_from_product(search_data)

        product = {
            'link': f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
            'article': article,
            'name': search_data.get('name'),
            'price': price,
            'rating': search_data.get('reviewRating'),
            'reviews_count': search_data.get('feedbacks'),
            'seller': search_data.get('supplier'),
            'seller_link': f"https://www.wildberries.ru/seller/{search_data.get('supplierId')}" if search_data.get('supplierId') else '',
            'description': '',
            'characteristics': '{}',
            'sizes': '',
            'images': '',
            'stocks': 0,
            'country': None
        }

        if details:
            product['description'] = details.get('description', '')

            characteristics = extract_characteristics(details)
            product['characteristics'] = json.dumps(characteristics, ensure_ascii=False)
            product['country'] = characteristics.get('Страна производства')

            sizes = extract_sizes(details)
            product['sizes'] = ','.join(sizes)

            photo_count = details.get('media', {}).get('photo_count', 0)
            if photo_count > 0:
                basket = self.basket_cache.get(article, '12')
                images = generate_image_urls(article, basket, photo_count)
                product['images'] = ','.join(images)

        return product

    def parse_catalog(self, query: str, max_pages: int = 2) -> List[Dict]:
        """
        Полный парсинг каталога товаров.

        Args:
            query: Поисковый запрос
            max_pages: Максимальное количество страниц

        Returns:
            Список товаров с полной информацией
        """
        logger.info("Начало парсинга по запросу: %s", query)

        search_results = self.search_products(query, max_pages)

        if not search_results:
            logger.warning("Товары не найдены")
            return []

        logger.info("Найдено товаров: %s", len(search_results))

        save_json(search_results, f"{self.json_dir}/search_results.json")

        articles = [p['id'] for p in search_results]
        details_map = self.get_product_details_batch(articles)

        full_catalog = []
        for i, product in enumerate(search_results, 1):
            article = product['id']
            details = details_map.get(article)

            if details:
                logger.info("[%s/%s] Артикул %s - данные получены", i, len(search_results), article)
                save_json(details, f"{self.json_dir}/details_{article}.json")
            else:
                logger.info("[%s/%s] Артикул %s - детали отсутствуют", i, len(search_results), article)

            enriched = self.extract_product_info(product, details)
            full_catalog.append(enriched)

        return full_catalog

    def save_to_excel(self, data: List[Dict], filename: str) -> str:
        """
        Сохранение данных в Excel файл.

        Args:
            data: Список товаров
            filename: Имя файла

        Returns:
            Полный путь к сохраненному файлу
        """
        filepath = f"{self.xlsx_dir}/{filename}"
        dataframe = pd.DataFrame(data)

        columns = ['link', 'article', 'name', 'price', 'rating', 'reviews_count',
                  'seller', 'seller_link', 'country', 'sizes', 'images',
                  'description', 'characteristics', 'stocks']

        existing_columns = [col for col in columns if col in dataframe.columns]
        dataframe = dataframe[existing_columns]

        dataframe.to_excel(filepath, index=False, engine='openpyxl')
        logger.info("Сохранено %s записей в %s", len(data), filepath)

        return filepath
