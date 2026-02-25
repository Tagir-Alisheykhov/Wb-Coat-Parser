"""Точка входа для запуска парсера Wildberries."""

import time
import logging
from src.wb_parser.parser import WildberriesParser

logger = logging.getLogger(__name__)


def filter_products(catalog: list) -> list:
    """
    Фильтрация товаров по заданным критериям.

    Args:
        catalog: Полный каталог товаров

    Returns:
        Отфильтрованный список товаров
    """
    return [
        product for product in catalog
        if product.get('rating') and product['rating'] >= 4.5
        and product.get('price') and product['price'] <= 10000
        and product.get('country') and product['country']
        and 'россия' in product['country'].lower()
    ]


def print_statistics(catalog: list, filtered: list, elapsed_time: float) -> None:
    """
    Вывод статистики парсинга.

    Args:
        catalog: Полный каталог
        filtered: Отфильтрованный каталог
        elapsed_time: Время выполнения
    """
    logger.info("=" * 50)
    logger.info("ИТОГИ ПАРСИНГА")
    logger.info("=" * 50)
    logger.info("Время выполнения: %.1f сек", elapsed_time)
    logger.info("Всего товаров: %s", len(catalog))
    logger.info("Товаров с ценами: %s", sum(1 for p in catalog if p['price']))
    logger.info("Товаров с деталями: %s", sum(1 for p in catalog if p['description']))
    logger.info("Отфильтровано: %s", len(filtered))

    if catalog:
        logger.info("\nПримеры цен:")
        for product in catalog[:5]:
            logger.info("  %s...: %s ₽", product['name'][:40], product['price'])


def main():
    """Основная функция запуска парсера."""
    query = "пальто из натуральной шерсти"
    parser = WildberriesParser(data_dir="data")

    start_time = time.time()
    catalog = parser.parse_catalog(query, max_pages=2)

    if catalog:
        full_path = parser.save_to_excel(catalog, "full_catalog.xlsx")

        filtered = filter_products(catalog)
        filtered_path = parser.save_to_excel(filtered, "filtered_catalog.xlsx")

        elapsed_time = time.time() - start_time
        print_statistics(catalog, filtered, elapsed_time)

        logger.info("\nФайлы сохранены:")
        logger.info("  Полный каталог: %s", full_path)
        logger.info("  Отфильтрованный: %s", filtered_path)
    else:
        logger.error("Не удалось получить данные")


if __name__ == "__main__":
    main()