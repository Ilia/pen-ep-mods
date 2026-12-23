def pytest_configure(config):
    config.addinivalue_line("markers", "slow: reads the real firmware (deselect with -m \"not slow\")")
