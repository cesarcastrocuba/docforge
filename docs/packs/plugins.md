# Plugins

Renderers and extractors can be provided by installed packages through the entry
point groups `docforge.renderers` and `docforge.extractors`. Only installed
packages are loaded; project files and YAML never provide executable code. A
plugin that fails to load produces a warning and does not break the CLI. A plugin
cannot silently replace a built-in format or extension: the built-in wins and a
collision warning is shown. `uv run docforge doctor` lists loaded plugins and any
plugin warnings.
