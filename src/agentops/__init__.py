from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("agentops")
except PackageNotFoundError:  # frozen build without installed metadata
    __version__ = "0.2.4"
