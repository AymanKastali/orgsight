import importlib


def test_package_imports():
    package = importlib.import_module("orgsight")

    assert package.__name__ == "orgsight"
