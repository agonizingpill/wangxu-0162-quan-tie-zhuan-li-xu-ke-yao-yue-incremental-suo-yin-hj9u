"""权帖 · 专利许可要约增量索引。按命令和资源名称注册业务入口。"""
from domain import register_handler
from domain import quote_handler
from domain import publish_handler
from domain import seek_handler
from domain import introduce_handler

ACTIONS = {
    'register': register_handler,
    'quote': quote_handler,
    'publish': publish_handler,
    'seek': seek_handler,
    'introduce': introduce_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '权帖 · 专利许可要约增量索引'
