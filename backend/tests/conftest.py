"""pytest 全局配置：注册 live 标记。"""


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "live: 需要真实 DeepSeek API Key 的联网测试（仅当 YOLOPEST_LIVE_LLM=1 时运行）",
    )
